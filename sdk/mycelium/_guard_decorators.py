"""Sync/async decorator-pair boilerplate shared by the tool-dispatch guards.

``budget_guard``, ``loop_guard``, and ``scope_guard`` each exposed an async
decorator, a sync decorator, and an ``apply_*`` dispatcher that only differed
in which ``Guard.check(...)`` call they made before the wrapped tool body ran.
``make_guard_decorators`` builds that trio once per guard module.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Awaitable, Callable
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")

CheckCall = Callable[..., None]


def make_guard_decorators(
    marker_attr: str,
    check_call: CheckCall,
    *,
    async_doc: str = "",
    sync_doc: str = "",
    apply_doc: str = "",
) -> tuple[Callable[..., Any], Callable[..., Any], Callable[..., Any]]:
    """Return ``(guard_async, guard_sync, apply_guard)`` for one guard kind.

    ``check_call(guard, name, args, kwargs, **decorator_kwargs)`` runs before
    the wrapped function on every call; ``decorator_kwargs`` are whatever
    extra keyword arguments the decorator itself was given (e.g. loop_guard's
    ``side_effect_class``). ``*_doc`` become each returned function's
    ``__doc__``, since the generic closures below have none of their own.
    """

    def _mark(func: Callable[..., Any]) -> None:
        setattr(func, marker_attr, True)

    def guard_async(
        guard: Any, *, tool_name: str | None = None, **decorator_kwargs: Any
    ) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
        def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
            name = tool_name or func.__name__

            @functools.wraps(func)
            async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                check_call(guard, name, args, kwargs, **decorator_kwargs)
                return await func(*args, **kwargs)

            _mark(wrapper)
            return wrapper

        return decorator

    def guard_sync(
        guard: Any, *, tool_name: str | None = None, **decorator_kwargs: Any
    ) -> Callable[[Callable[P, R]], Callable[P, R]]:
        def decorator(func: Callable[P, R]) -> Callable[P, R]:
            name = tool_name or func.__name__

            @functools.wraps(func)
            def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                check_call(guard, name, args, kwargs, **decorator_kwargs)
                return func(*args, **kwargs)

            _mark(wrapper)
            return wrapper

        return decorator

    def apply_guard(
        func: Callable[..., Any],
        guard: Any,
        *,
        tool_name: str | None = None,
        **decorator_kwargs: Any,
    ) -> Callable[..., Any]:
        name = tool_name or getattr(func, "__name__", "tool")
        if inspect.iscoroutinefunction(func):
            return guard_async(guard, tool_name=name, **decorator_kwargs)(func)
        return guard_sync(guard, tool_name=name, **decorator_kwargs)(func)

    guard_async.__doc__ = async_doc
    guard_sync.__doc__ = sync_doc
    apply_guard.__doc__ = apply_doc
    return guard_async, guard_sync, apply_guard
