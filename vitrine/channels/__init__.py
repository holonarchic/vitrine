"""Finds every channel file in this folder. See vitrine/channel.py for the interface."""

import importlib
import pkgutil

from vitrine.channel import Channel


def load() -> dict[str, Channel]:
    found: dict[str, Channel] = {}
    for module in pkgutil.iter_modules(__path__):
        channel = importlib.import_module(f"{__name__}.{module.name}").CHANNEL
        if channel.id in found:
            raise ValueError(f"two channel files use the id `{channel.id}`")
        found[channel.id] = channel
    return found
