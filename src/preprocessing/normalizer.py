"""Parse, validate, and normalize voice-agent conversation transcripts."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from src.config import get_config
from src.models.schemas import ConversationInput, SpeakerRole, TranscriptTurn


class TranscriptValidationError(ValueError):
    """Raised when an incoming transcript is empty, missing, or malformed."""


_SPEAKER_LINE_RE = re.compile(
    r"^\s*(?:\[\d{1,2}:\d{2}(?::\d{2})?\]\s*)?(agent|ai\s*agent|ai|bot|assistant|rep|customer|user|caller|client)\s*[:\-]\s*(.+)$",
    re.IGNORECASE,
)

_WHITESPACE_RE = re.compile(r"\s+")
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200d\ufeff]")


@dataclass(frozen=True)
class NormalizedConversation:
    """Validated and normalized conversation ready for policy & NLP analysis."""

    external_id: str | None
    channel: str
    agent_id: str | None
    customer_id: str | None
    turns: List[Tuple[SpeakerRole, str, str]]  # (speaker, raw_text, normalized_text)
    content_hash: str
    metadata: Dict[str, Any]
    is_synthetic: bool


def normalize_text(text: str) -> str:
    """Normalize unicode, strip zero-width chars, and collapse excessive whitespace."""
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def _map_speaker(raw_speaker: str) -> SpeakerRole:
    s = raw_speaker.strip().lower()
    if s in {"agent", "ai agent", "ai", "bot", "assistant", "rep", "system"}:
        return SpeakerRole.AGENT
    if s in {"customer", "user", "caller", "client", "human"}:
        return SpeakerRole.CUSTOMER
    return SpeakerRole.UNKNOWN


def parse_raw_transcript(raw_text: str) -> List[TranscriptTurn]:
    """Parse plain-text transcript lines into structured TranscriptTurn items."""
    if not raw_text or not raw_text.strip():
        raise TranscriptValidationError("Transcript text is empty.")

    config = get_config()
    if len(raw_text) > config.max_transcript_chars:
        raise TranscriptValidationError(
            f"Transcript length ({len(raw_text)} chars) exceeds maximum allowed ({config.max_transcript_chars})."
        )

    turns: List[TranscriptTurn] = []
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _SPEAKER_LINE_RE.match(line)
        if match:
            speaker = _map_speaker(match.group(1))
            utterance = match.group(2).strip()
            if utterance:
                turns.append(TranscriptTurn(speaker=speaker, text=utterance))
        else:
            # Treat unlabeled single/multi-line utterances carefully: if previous turn exists
            # and there are no speaker prefixes anywhere, keep as unknown; otherwise append sentence.
            if turns and not any(
                _SPEAKER_LINE_RE.match(l.strip()) for l in raw_text.splitlines() if l.strip()
            ):
                turns.append(TranscriptTurn(speaker=SpeakerRole.UNKNOWN, text=line))
            elif turns:
                prev = turns[-1]
                turns[-1] = TranscriptTurn(
                    speaker=prev.speaker, text=f"{prev.text} {line}", timestamp=prev.timestamp
                )
            else:
                turns.append(TranscriptTurn(speaker=SpeakerRole.UNKNOWN, text=line))

    if not turns:
        raise TranscriptValidationError("No valid conversational turns found in transcript.")
    if len(turns) > config.max_turns_per_conversation:
        raise TranscriptValidationError(
            f"Conversation turn count ({len(turns)}) exceeds limit ({config.max_turns_per_conversation})."
        )
    return turns


def normalize_conversation_input(payload: ConversationInput) -> NormalizedConversation:
    """Validate and normalize a ConversationInput into a canonical representation."""
    config = get_config()

    if payload.turns is not None and len(payload.turns) > 0:
        turns_in = payload.turns
    elif payload.raw_transcript is not None:
        turns_in = parse_raw_transcript(payload.raw_transcript)
    else:
        raise TranscriptValidationError(
            "Conversation must provide either non-empty 'turns' or 'raw_transcript'."
        )

    if len(turns_in) > config.max_turns_per_conversation:
        raise TranscriptValidationError(
            f"Turn count ({len(turns_in)}) exceeds maximum ({config.max_turns_per_conversation})."
        )

    normalized_turns: List[Tuple[SpeakerRole, str, str]] = []
    total_chars = 0
    for turn in turns_in:
        raw_t = turn.text.strip()
        norm_t = normalize_text(raw_t)
        if not norm_t:
            raise TranscriptValidationError("Transcript contains an empty turn after normalization.")
        total_chars += len(norm_t)
        if total_chars > config.max_transcript_chars:
            raise TranscriptValidationError(
                f"Total transcript characters exceed maximum ({config.max_transcript_chars})."
            )
        normalized_turns.append((turn.speaker, raw_t, norm_t))

    if not normalized_turns:
        raise TranscriptValidationError("Normalized conversation has zero turns.")

    canonical_payload = json.dumps(
        [{"s": spk.value, "t": norm.lower()} for spk, _, norm in normalized_turns],
        separators=(",", ":"),
    )
    content_hash = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

    return NormalizedConversation(
        external_id=payload.external_id,
        channel=(payload.channel or "voice").strip() or "voice",
        agent_id=payload.agent_id,
        customer_id=payload.customer_id,
        turns=normalized_turns,
        content_hash=content_hash,
        metadata=payload.metadata or {},
        is_synthetic=bool(payload.is_synthetic),
    )


def parse_uploaded_json(raw_bytes: bytes) -> List[ConversationInput]:
    """Parse uploaded JSON file supporting single object, list, or {conversations: [...]}."""
    if not raw_bytes or not raw_bytes.strip():
        raise TranscriptValidationError("Uploaded JSON file is empty.")
    try:
        decoded = raw_bytes.decode("utf-8")
        data = json.loads(decoded)
    except UnicodeDecodeError as exc:
        raise TranscriptValidationError(f"JSON file must be valid UTF-8: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise TranscriptValidationError(f"Malformed JSON file: {exc}") from exc

    if isinstance(data, dict):
        if "conversations" in data and isinstance(data["conversations"], list):
            items = data["conversations"]
        else:
            items = [data]
    elif isinstance(data, list):
        items = data
    else:
        raise TranscriptValidationError("JSON root must be an object or an array of conversations.")

    if not items:
        raise TranscriptValidationError("JSON file contains zero conversations.")

    parsed: List[ConversationInput] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise TranscriptValidationError(f"Item at index {idx} is not a JSON object.")
        # Accept aliases like 'transcript' or 'messages' gracefully
        mapped = dict(item)
        if "turns" not in mapped and "messages" in mapped:
            mapped["turns"] = mapped.pop("messages")
        if "raw_transcript" not in mapped and "transcript" in mapped:
            mapped["raw_transcript"] = mapped.pop("transcript")
        if "turns" in mapped and isinstance(mapped["turns"], list):
            clean_turns = []
            for t in mapped["turns"]:
                if not isinstance(t, dict):
                    raise TranscriptValidationError(f"Malformed turn in conversation {idx}.")
                spk = _map_speaker(str(t.get("speaker", t.get("role", "unknown"))))
                txt = str(t.get("text", t.get("content", t.get("message", ""))))
                clean_turns.append(TranscriptTurn(speaker=spk, text=txt, timestamp=t.get("timestamp")))
            mapped["turns"] = clean_turns
        parsed.append(ConversationInput(**mapped))
    return parsed


def parse_uploaded_csv(raw_bytes: bytes) -> List[ConversationInput]:
    """Parse uploaded CSV supporting both row-per-conversation and row-per-turn schemas."""
    if not raw_bytes or not raw_bytes.strip():
        raise TranscriptValidationError("Uploaded CSV file is empty.")
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise TranscriptValidationError(f"CSV file must be valid UTF-8: {exc}") from exc

    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise TranscriptValidationError("CSV file is missing a header row.")

    headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    rows = list(reader)
    if not rows:
        raise TranscriptValidationError("CSV file contains no data rows.")

    # Format 1: row-per-turn (has 'text' or 'message' and 'speaker')
    if ("text" in headers or "message" in headers) and "speaker" in headers:
        conv_id_col = headers.get("conversation_id") or headers.get("external_id") or headers.get("id")
        text_col = headers.get("text") or headers.get("message")
        speaker_col = headers["speaker"]
        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for idx, row in enumerate(rows):
            cid = (row.get(conv_id_col) if conv_id_col else None) or f"csv-conv-{idx}"
            grouped[cid.strip()].append(row)

        results: List[ConversationInput] = []
        for cid, group_rows in grouped.items():
            turns: List[TranscriptTurn] = []
            for gr in group_rows:
                txt = (gr.get(text_col) or "").strip()
                if not txt:
                    continue
                spk = _map_speaker(gr.get(speaker_col) or "unknown")
                turns.append(TranscriptTurn(speaker=spk, text=txt))
            if not turns:
                raise TranscriptValidationError(f"Conversation '{cid}' in CSV has no non-empty turns.")
            first = group_rows[0]
            results.append(
                ConversationInput(
                    external_id=cid,
                    channel=(first.get(headers.get("channel", ""), "") or "voice").strip(),
                    agent_id=(first.get(headers.get("agent_id", ""), "") or None),
                    customer_id=(first.get(headers.get("customer_id", ""), "") or None),
                    turns=turns,
                )
            )
        return results

    # Format 2: row-per-conversation (has 'transcript' or 'raw_transcript' or 'conversation')
    transcript_col = (
        headers.get("transcript")
        or headers.get("raw_transcript")
        or headers.get("conversation")
    )
    if not transcript_col:
        raise TranscriptValidationError(
            "CSV must include either ('speaker', 'text') columns or a 'transcript' column."
        )

    results = []
    for idx, row in enumerate(rows):
        raw_t = (row.get(transcript_col) or "").strip()
        if not raw_t:
            raise TranscriptValidationError(f"CSV row {idx + 1} has an empty transcript.")
        cid_col = headers.get("conversation_id") or headers.get("external_id") or headers.get("id")
        ext_id = (row.get(cid_col) or f"csv-row-{idx + 1}").strip() if cid_col else f"csv-row-{idx + 1}"
        results.append(
            ConversationInput(
                external_id=ext_id,
                channel=(row.get(headers.get("channel", ""), "") or "voice").strip(),
                agent_id=(row.get(headers.get("agent_id", ""), "") or None),
                customer_id=(row.get(headers.get("customer_id", ""), "") or None),
                raw_transcript=raw_t,
            )
        )
    return results
