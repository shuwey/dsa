# -*- coding: utf-8 -*-
"""Auth endpoint - authentication status and validation"""
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.deps import get_config_dep, get_system_config_service
from src.config import Config
from src.services.system_config_service import SystemConfigService

logger = logging.getLogger(__name__)
router = APIRouter()


class AuthStatusResponse(BaseModel):
    enabled: bool
    message: str


class ValidateTokenResponse(BaseModel):
    valid: bool
    user_id: str | None = None


@router.get("/status", response_model=AuthStatusResponse, summary="获取认证状态")
def get_auth_status(
    config: Config = Depends(get_config_dep),
) -> AuthStatusResponse:
    """Return current authentication status."""
    return AuthStatusResponse(
        enabled=False,  # Auth is optional in this system
        message="Authentication is optional in this deployment",
    )


@router.post("/validate", response_model=ValidateTokenResponse, summary="验证Token")
def validate_token(token: str) -> ValidateTokenResponse:
    """Validate an authentication token (placeholder)."""
    return ValidateTokenResponse(valid=False)
