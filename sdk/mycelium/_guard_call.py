"""Tool argument handling shared by the entity and destructive-confirmation guards."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from mycelium.transition import LEDGER_KWARG_KEYS


def _split_bookkeeping(
    func: Callable[..., Any], kwargs: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    extra = {key: value for key, value in kwargs.items() if key in LEDGER_KWARG_KEYS}
    known = {key: value for key, value in kwargs.items() if key not in LEDGER_KWARG_KEYS}
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return known, extra
    if any(
        param.kind is inspect.Parameter.VAR_KEYWORD
        for param in signature.parameters.values()
    ):
        return known, extra
    names = set(signature.parameters)
    for key, value in list(known.items()):
        if key not in names:
            extra[key] = value
            del known[key]
    return known, extra


def _bound_mapping(
    func: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]
) -> dict[str, Any]:
    try:
        signature = inspect.signature(func)
        bound = signature.bind_partial(*args, **kwargs)
        return dict(bound.arguments)
    except (TypeError, ValueError):
        return dict(kwargs)


def _rebuild_call(
    func: Callable[..., Any],
    args: tuple[Any, ...],
    mapping: dict[str, Any],
    extra: dict[str, Any],
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    new_args = list(args)
    new_kwargs = dict(extra)
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        new_kwargs.update(mapping)
        return tuple(new_args), new_kwargs
    positional = [
        param
        for param in signature.parameters.values()
        if param.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]
    for index, param in enumerate(positional):
        if param.name in mapping and index < len(new_args):
            new_args[index] = mapping[param.name]
        elif param.name in mapping:
            new_kwargs[param.name] = mapping[param.name]
    positional_names = {param.name for param in positional}
    for key, value in mapping.items():
        if key not in positional_names:
            new_kwargs[key] = value
    return tuple(new_args), new_kwargs
