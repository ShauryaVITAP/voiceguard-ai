"""Policy management CRUD routes."""

from __future__ import annotations

import re
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.deps import get_repository
from src.database.repository import DatabaseOperationError, VoiceGuardRepository
from src.models.schemas import PolicyRuleSchema, PolicyRuleUpdate

router = APIRouter(prefix="/api/policies", tags=["Policies"])


def _validate_regex_patterns(patterns: List[str] | None) -> None:
    if not patterns:
        return
    for p in patterns:
        try:
            re.compile(p)
        except re.error as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid regular expression '{p}': {exc}",
            ) from exc


@router.get("", response_model=List[PolicyRuleSchema])
def list_policies(
    repo: VoiceGuardRepository = Depends(get_repository),
) -> List[PolicyRuleSchema]:
    """Return all configured policy detection rules."""
    try:
        return repo.list_policies(enabled_only=False)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.post("", response_model=PolicyRuleSchema, status_code=status.HTTP_201_CREATED)
def create_policy(
    rule: PolicyRuleSchema,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> PolicyRuleSchema:
    """Create a new configurable policy detection rule."""
    _validate_regex_patterns(rule.patterns)
    _validate_regex_patterns(rule.safe_context_patterns)
    try:
        return repo.create_policy(rule)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.patch("/{rule_id}", response_model=PolicyRuleSchema)
def update_policy(
    rule_id: str,
    patch: PolicyRuleUpdate,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> PolicyRuleSchema:
    """Update or toggle an existing policy rule."""
    _validate_regex_patterns(patch.patterns)
    _validate_regex_patterns(patch.safe_context_patterns)
    try:
        updated = repo.update_policy(rule_id, patch)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy rule '{rule_id}' not found.",
        )
    return updated


@router.delete("/{rule_id}")
def delete_policy(
    rule_id: str,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> Dict[str, object]:
    """Delete a policy rule."""
    try:
        deleted = repo.delete_policy(rule_id)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy rule '{rule_id}' not found.",
        )
    return {"deleted": True, "rule_id": rule_id}
