# -*- coding: utf-8 -*-
"""System Config endpoint - runtime configuration management"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from api.deps import get_system_config_service
from src.services.system_config_service import SystemConfigService

logger = logging.getLogger(__name__)
router = APIRouter()


class ConfigGetResponse(BaseModel):
    key: str
    value: str | None = None


class ConfigSetRequest(BaseModel):
    key: str
    value: str


class ConfigSetResponse(BaseModel):
    key: str
    value: str
    message: str


class ConfigListResponse(BaseModel):
    config: dict


@router.get("/{key}", response_model=ConfigGetResponse, summary="获取配置项")
def get_config_item(
    key: str,
    service: SystemConfigService = Depends(get_system_config_service),
) -> ConfigGetResponse:
    """Get a single config value by key."""
    value = service.get(key)
    return ConfigGetResponse(key=key, value=str(value) if value is not None else None)


@router.post("/set", response_model=ConfigSetResponse, summary="设置配置项")
def set_config_item(
    request: ConfigSetRequest,
    service: SystemConfigService = Depends(get_system_config_service),
) -> ConfigSetResponse:
    """Set a runtime config override (not persisted across restarts)."""
    service.set(request.key, request.value)
    return ConfigSetResponse(
        key=request.key,
        value=request.value,
        message="Config value updated (runtime only)",
    )


@router.get("", response_model=ConfigListResponse, summary="获取全部配置")
def get_all_config(
    service: SystemConfigService = Depends(get_system_config_service),
) -> ConfigListResponse:
    """Return all config values (including runtime overrides)."""
    return ConfigListResponse(config=service.get_all())
