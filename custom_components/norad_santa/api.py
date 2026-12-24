"""Async client for the NORAD Tracks Santa route feed."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import aiohttp

from .const import ROOT_REFRESH, ROOT_URL, ROUTE_BASE_URL
from .czml import (
    MAX_TIME,
    SantaSnapshot,
    Stop,
    build_snapshot,
    document_for,
    parse_stops,
    root_documents,
    strip_jsonp,
)


class NoradSantaError(Exception):
    """Raised when the feed cannot be read."""


class NoradSantaClient:
    """Fetches the root index and the 15-minute CZML slices, with caching."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._root: list[dict[str, Any]] | None = None
        self._root_fetched: datetime | None = None
        self._docs: dict[str, list[dict[str, Any]]] = {}
        self._full_route: list[Stop] | None = None
        self._full_route_doc: str | None = None

    async def _get(self, url: str) -> list[dict[str, Any]]:
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                resp.raise_for_status()
                text = await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise NoradSantaError(f"Error fetching {url}: {err}") from err
        try:
            return strip_jsonp(text)
        except ValueError as err:
            raise NoradSantaError(f"Unexpected data from {url}: {err}") from err

    async def async_root(self, now: datetime) -> list[dict[str, Any]]:
        if (
            self._root is None
            or self._root_fetched is None
            or now - self._root_fetched >= ROOT_REFRESH
        ):
            try:
                self._root = await self._get(ROOT_URL)
                self._root_fetched = now
            except NoradSantaError:
                if self._root is None:
                    raise
        return self._root

    async def async_document(self, name: str) -> list[dict[str, Any]]:
        if name not in self._docs:
            # Slice names are content-hashed, so a cached slice never goes stale.
            self._docs[name] = await self._get(ROUTE_BASE_URL + name)
            keep = {name, self._full_route_doc}
            for old in [k for k in self._docs if k not in keep]:
                del self._docs[old]
        return self._docs[name]

    async def async_full_route(self, now: datetime) -> list[Stop]:
        """Every stop of the night, from the final (open-ended) slice."""
        root = await self.async_root(now)
        last = max(root_documents(root), key=lambda d: d[0])
        name = last[2] if last[1] >= MAX_TIME else None
        if name is None:
            return []
        if self._full_route is None or self._full_route_doc != name:
            self._full_route_doc = name
            self._full_route = parse_stops(await self.async_document(name))
        return self._full_route

    async def async_snapshot(self, now: datetime) -> SantaSnapshot:
        root = await self.async_root(now)
        name = document_for(root, now)
        if name is None:
            raise NoradSantaError(f"No route document covers {now.isoformat()}")
        return build_snapshot(await self.async_document(name), now, name)
