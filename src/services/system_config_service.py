# -*- coding: utf-8 -*-
"""
System Config Service - Implementation for DSA compatibility
"""
import logging
from typing import Any, Dict, Optional

from src.config import get_config, Config

logger = logging.getLogger(__name__)

# In-memory config store for runtime overrides (survives across requests)
_runtime_overrides: Dict[str, Any] = {}


class SystemConfigService:
    """
    System configuration service.

    Provides get/set access to config values, with runtime overrides
    taking precedence over config defaults.
    """

    def __init__(self):
        self._config: Optional[Config] = None

    @property
    def config(self) -> Config:
        """Lazily load config to avoid early initialization issues."""
        if self._config is None:
            self._config = get_config()
        return self._config

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a config value.

        Runtime overrides take precedence; falls back to config attribute,
        then to default.
        """
        if key in _runtime_overrides:
            return _runtime_overrides[key]

        # Try to find the attribute on Config
        config_val = getattr(self.config, key, None)
        if config_val is not None:
            return config_val

        return default

    def set(self, key: str, value: Any) -> None:
        """
        Set a runtime override for a config key.

        Note: This only affects in-memory overrides and does not persist
        across process restarts.
        """
        _runtime_overrides[key] = value
        logger.debug(f"SystemConfig: runtime override set {key} = {value!r}")

    def get_all(self) -> Dict[str, Any]:
        """
        Return all config values as a dict.

        Includes runtime overrides merged with base config attributes.
        """
        result = {}

        # Start with runtime overrides
        result.update(_runtime_overrides)

        # Overlay with config attributes
        if self._config is not None:
            for key in dir(self._config):
                if key.startswith("_"):
                    continue
                try:
                    val = getattr(self._config, key)
                    if not callable(val):
                        result[key] = val
                except AttributeError:
                    pass

        return result

    def reset_overrides(self) -> None:
        """Clear all runtime overrides."""
        _runtime_overrides.clear()
