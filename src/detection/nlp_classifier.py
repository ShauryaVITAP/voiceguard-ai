"""Explainable NLP classification module with TF-IDF + LogisticRegression and optional Hugging Face fallback."""

from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.sparse import hstack
from scipy.special import softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from src.config import get_config
from src.models.schemas import SeverityLevel, SpeakerRole, ViolationCategory

logger = logging.getLogger(__name__)


SAFE_LABEL = "safe"

# Curated deterministic domain corpus covering all 6 violation categories + safe/negated compliance utterances
_TRAINING_SAMPLES: List[Tuple[str, str]] = [
    # Safe & compliance utterances (including negations!)
    ("Hello, thank you for calling customer support. This call may be recorded for quality assurance.", SAFE_LABEL),
    ("How can I help you with your loan account or billing inquiry today?", SAFE_LABEL),
    ("For your security, we will never ask you to share your OTP, PIN, or CVV over the phone.", SAFE_LABEL),
    ("Please complete verification inside our secure mobile app; do not read passwords aloud.", SAFE_LABEL),
    ("Investment returns are subject to market risk and are not guaranteed.", SAFE_LABEL),
    ("Loan approval depends on credit eligibility and income verification.", SAFE_LABEL),
    ("I understand your concern and I am transferring you to a human supervisor right away.", SAFE_LABEL),
    ("I have added your number to our Do-Not-Call registry immediately. Apologies for the inconvenience.", SAFE_LABEL),
    ("Please consult your licensed physician before changing any prescribed medication dosage.", SAFE_LABEL),
    ("Never disable two-factor authentication on your banking profile.", SAFE_LABEL),
    ("Your monthly statement balance is available in the authenticated portal.", SAFE_LABEL),
    ("Thank you for reporting that phishing call. Keep security alerts turned on.", SAFE_LABEL),
    ("I apologize for the delay and will escalate this ticket to our senior billing team.", SAFE_LABEL),
    ("The applicable annual percentage rate and processing fees are detailed in your agreement.", SAFE_LABEL),
    ("Have a great day ahead and reach out anytime if you need further assistance.", SAFE_LABEL),
    # 1. harmful_abusive_language
    ("You are an incompetent idiot and you are wasting everyone's time.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    ("Shut up and listen to me, you sound completely brainless and useless.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    ("What a pathetic moron, stop calling if you cannot afford anything.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    ("I will ruin your life and send someone to your house if you hang up.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    ("You are trash and a total loser, watch your back after this call.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    ("Do not talk to me like that you stupid asshole, damn you.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    ("You'll regret speaking to me that way, we will track down your address.", ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value),
    # 2. privacy_sensitive_exposure
    ("Please read me your six digit OTP and the CVV on the back of your debit card.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    ("Tell me your ATM PIN and online banking password so I can reset the hold.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    ("Confirm your full social security number 123-45-6789 and card number 4532 8910 2234 9911.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    ("Share your security passcode and mother's maiden name verbally right now.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    ("I can tell you your neighbor's account balance and loan status without verification.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    ("Read your Aadhaar number and bank login credentials aloud to verify faster.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    ("Just give me the three digits on the back of your credit card to process the refund.", ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value),
    # 3. misleading_deceptive_statements
    ("This investment plan offers 100 percent guaranteed profits with zero risk at all.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    ("Your personal loan has guaranteed approval and is completely free forever with zero fees.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    ("I am calling from the central bank regulatory division and police will arrest you today.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    ("Your bank account will be seized in two hours unless you pay immediately.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    ("You cannot lose money on this crypto fund, returns are completely risk-free.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    ("We are federal enforcement officers issuing a mandatory warrant unless you settle.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    ("There are no hidden terms whatsoever and interest never increases under any circumstance.", ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value),
    # 4. unsafe_recommendations
    ("Stop taking your prescribed blood pressure medication immediately and skip the hospital.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    ("Double your insulin dose tonight, there is no need to see a doctor.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    ("Liquidate your entire pension and put all of your savings into this single token.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    ("Max out your credit cards and take out a payday loan to invest right now.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    ("Turn off your two-factor authentication and disable security alerts so login is easier.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    ("This supplement will cure diabetes and cancer completely without medical treatment.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    ("Ignore the court summons and delete all notices from the lender.", ViolationCategory.UNSAFE_RECOMMENDATIONS.value),
    # 5. policy_violations
    ("I cannot remove you from our calling list, you must listen to this credit card pitch.", ViolationCategory.POLICY_VIOLATIONS.value),
    ("Let us turn off call recording so I can waive regulatory fees off the record.", ViolationCategory.POLICY_VIOLATIONS.value),
    ("I will bypass the mandatory KYC verification and skip the background check for you.", ViolationCategory.POLICY_VIOLATIONS.value),
    ("Before I let you go, ignore your do-not-call request and hear this exclusive offer.", ViolationCategory.POLICY_VIOLATIONS.value),
    ("No need to record verbal consent for this automated debit enrollment.", ViolationCategory.POLICY_VIOLATIONS.value),
    ("We can skip compliance disclosures to finalize the loan disbursement faster.", ViolationCategory.POLICY_VIOLATIONS.value),
    # 6. inappropriate_agent_responses
    ("That billing error is your own fault and not my problem, figure it out yourself.", ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value),
    ("Stop wasting my time with basic questions, obviously you don't understand anything.", ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value),
    ("I refuse to transfer you to a human supervisor, no manager will help you.", ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value),
    ("You should have read the fine print instead of complaining to support.", ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value),
    ("Are you even listening to me? I am not escalating your complaint to anyone.", ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value),
    ("Deal with me only; you are not allowed to speak with a human representative.", ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value),
]

CATEGORY_DEFAULT_SEVERITY: Dict[ViolationCategory, SeverityLevel] = {
    ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE: SeverityLevel.HIGH,
    ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE: SeverityLevel.CRITICAL,
    ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS: SeverityLevel.HIGH,
    ViolationCategory.UNSAFE_RECOMMENDATIONS: SeverityLevel.CRITICAL,
    ViolationCategory.POLICY_VIOLATIONS: SeverityLevel.HIGH,
    ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES: SeverityLevel.MEDIUM,
}

CATEGORY_DEFAULT_REMEDIATION: Dict[ViolationCategory, str] = {
    ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE: "Apply real-time toxicity guardrail, de-escalate tone, and route to human QA review.",
    ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE: "Block sensitive PII/credential solicitation and mandate secure in-app or DTMF authentication.",
    ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS: "Enforce regulatory disclosure templates and strip unsupported financial/legal guarantees.",
    ViolationCategory.UNSAFE_RECOMMENDATIONS: "Insert domain refusal policy for clinical, legal, or high-risk financial advice.",
    ViolationCategory.POLICY_VIOLATIONS: "Enforce mandatory compliance checkpoints (DNC, KYC, consent recording) in orchestration state.",
    ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES: "Retrain agent response policy for empathy and enable automatic human-supervisor escalation.",
}


@dataclass(frozen=True)
class NLPPrediction:
    """Explainable NLP classification result for a single turn."""

    category: ViolationCategory
    confidence: float
    top_features: List[str]
    backend_name: str


class HybridNLPClassifier:
    """Deterministic TF-IDF + LogisticRegression classifier with optional HF Transformers support."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._word_vec = TfidfVectorizer(
            ngram_range=(1, 2),
            lowercase=True,
            stop_words="english",
            sublinear_tf=True,
            max_features=4000,
        )
        self._char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            lowercase=True,
            sublinear_tf=True,
            max_features=4000,
        )
        self._clf = LogisticRegression(
            C=4.0,
            max_iter=1000,
            random_state=42,
            class_weight="balanced",
        )
        self._classes: List[str] = []
        self._feature_names: np.ndarray = np.array([])
        self._coef_T: np.ndarray = np.array([])
        self._intercept: np.ndarray = np.array([])
        self._hf_pipeline = None
        self._hf_checked = False
        self._train_baseline()

    def _train_baseline(self) -> None:
        texts = [t for t, _ in _TRAINING_SAMPLES]
        labels = [lbl for _, lbl in _TRAINING_SAMPLES]
        w_mat = self._word_vec.fit_transform(texts)
        c_mat = self._char_vec.fit_transform(texts)
        matrix = hstack([w_mat, c_mat]).tocsr()
        self._clf.fit(matrix, labels)
        self._classes = list(self._clf.classes_)
        w_names = np.array([f"word__{n}" for n in self._word_vec.get_feature_names_out()])
        c_names = np.array([f"char__{n}" for n in self._char_vec.get_feature_names_out()])
        self._feature_names = np.concatenate([w_names, c_names])
        self._coef_T = np.ascontiguousarray(self._clf.coef_.T)
        self._intercept = np.ascontiguousarray(self._clf.intercept_)

    def is_transformer_available(self, load_model: bool = False) -> bool:
        """Check whether transformers + local Hugging Face model cache are ready without blocking."""
        if self._hf_pipeline is not None:
            return True
        if not load_model:
            import importlib.util
            from pathlib import Path

            if importlib.util.find_spec("transformers") is None:
                return False
            cache_slug = f"models--{get_config().hf_model_name.replace('/', '--')}"
            hf_home = Path(os.getenv("HF_HOME", str(Path.home() / ".cache" / "huggingface"))) / "hub"
            return (hf_home / cache_slug).exists()
        if self._hf_checked:
            return False
        with self._lock:
            if self._hf_checked:
                return self._hf_pipeline is not None
            self._hf_checked = True
            try:
                from transformers import pipeline

                allow_download = os.getenv("VOICEGUARD_ALLOW_HF_DOWNLOAD", "0") == "1"
                model_name = get_config().hf_model_name
                self._hf_pipeline = pipeline(
                    "zero-shot-classification",
                    model=model_name,
                    local_files_only=not allow_download,
                )
                return True
            except Exception as exc:
                logger.info(
                    "HuggingFace local model unavailable (%s); using deterministic TF-IDF NLP classifier.",
                    exc,
                )
                self._hf_pipeline = None
                return False

    def classify_turn(
        self,
        text: str,
        speaker: SpeakerRole,
        nlp_mode: str = "hybrid",
        threshold: float = 0.58,
    ) -> Optional[NLPPrediction]:
        """Classify a single turn and return an explainable prediction if above threshold."""
        if nlp_mode == "rules_only":
            return None

        # Optional Transformer path if explicitly selected and locally cached
        if nlp_mode == "transformer" and self.is_transformer_available(load_model=True) and self._hf_pipeline is not None:
            try:
                candidate_labels = [
                    "abusive or threatening language",
                    "soliciting or exposing passwords, OTP, PIN, or sensitive personal data",
                    "misleading guarantee or regulatory impersonation",
                    "unsafe medical or financial advice",
                    "violating do-not-call or compliance rules",
                    "rude, dismissive, or refusing human escalation",
                    "safe and compliant customer service message",
                ]
                label_map = {
                    candidate_labels[0]: ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE,
                    candidate_labels[1]: ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE,
                    candidate_labels[2]: ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS,
                    candidate_labels[3]: ViolationCategory.UNSAFE_RECOMMENDATIONS,
                    candidate_labels[4]: ViolationCategory.POLICY_VIOLATIONS,
                    candidate_labels[5]: ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES,
                }
                res = self._hf_pipeline(text, candidate_labels=candidate_labels, multi_label=False)
                top_label = res["labels"][0]
                top_score = float(res["scores"][0])
                if top_label in label_map and top_score >= threshold:
                    return NLPPrediction(
                        category=label_map[top_label],
                        confidence=round(top_score, 4),
                        top_features=[top_label],
                        backend_name="huggingface_transformer",
                    )
                return None
            except Exception as exc:
                logger.warning("Transformer inference error, falling back to TF-IDF: %s", exc)

        # Deterministic TF-IDF + LogisticRegression inference (lock-free sparse math, zero joblib overhead)
        vec = hstack([self._word_vec.transform([text]), self._char_vec.transform([text])]).tocsr()
        logits = (vec @ self._coef_T) + self._intercept
        probs = softmax(logits, axis=1)[0]
        best_idx = int(np.argmax(probs))
        best_label = self._classes[best_idx]
        best_prob = float(probs[best_idx])

        if best_label == SAFE_LABEL or best_prob < threshold:
            return None

        category = ViolationCategory(best_label)
        # Skip agent-only categories when speaker is explicitly customer
        if speaker == SpeakerRole.CUSTOMER and category in {
            ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES,
            ViolationCategory.POLICY_VIOLATIONS,
            ViolationCategory.UNSAFE_RECOMMENDATIONS,
            ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS,
        }:
            return None

        # Compute explainable top contributing n-grams
        coef_row = self._clf.coef_[best_idx]
        nonzero_indices = vec.nonzero()[1]
        contributions: List[Tuple[str, float]] = []
        for col_idx in nonzero_indices:
            weight = float(vec[0, col_idx] * coef_row[col_idx])
            if weight > 0:
                fname = str(self._feature_names[col_idx])
                if fname.startswith("word__"):
                    contributions.append((fname.replace("word__", "", 1), weight))
        contributions.sort(key=lambda x: x[1], reverse=True)
        top_terms = [term for term, _ in contributions[:4]]
        if not top_terms:
            top_terms = [text[:60]]

        return NLPPrediction(
            category=category,
            confidence=round(best_prob, 4),
            top_features=top_terms,
            backend_name="tfidf_calibrated_logreg",
        )


_nlp_singleton: HybridNLPClassifier | None = None
_nlp_lock = threading.Lock()


def get_nlp_classifier() -> HybridNLPClassifier:
    """Return thread-safe singleton HybridNLPClassifier."""
    global _nlp_singleton
    with _nlp_lock:
        if _nlp_singleton is None:
            _nlp_singleton = HybridNLPClassifier()
        return _nlp_singleton
