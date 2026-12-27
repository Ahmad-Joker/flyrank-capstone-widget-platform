import logging
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)


@dataclass
class GeoResult:
    country: str | None = None
    city: str | None = None


class GeoProvider:
    def lookup(self, ip_address: str | None) -> GeoResult:
        raise NotImplementedError


class IpApiProvider(GeoProvider):
    def lookup(self, ip_address: str | None) -> GeoResult:
        if not ip_address:
            return GeoResult()
        response = httpx.get(f"http://ip-api.com/json/{ip_address}", timeout=2)
        response.raise_for_status()
        data = response.json()
        if data.get("status") == "fail":
            raise RuntimeError("ip-api failed")
        return GeoResult(country=data.get("country"), city=data.get("city"))


class IpapiProvider(GeoProvider):
    def lookup(self, ip_address: str | None) -> GeoResult:
        if not ip_address:
            return GeoResult()
        response = httpx.get(f"https://ipapi.co/{ip_address}/json/", timeout=2)
        response.raise_for_status()
        data = response.json()
        if data.get("error"):
            raise RuntimeError("ipapi failed")
        return GeoResult(country=data.get("country_name"), city=data.get("city"))


class GeoService:
    def __init__(self, providers: list[GeoProvider] | None = None) -> None:
        self.providers = providers or [IpApiProvider(), IpapiProvider()]

    def enrich(self, ip_address: str | None) -> GeoResult:
        for provider in self.providers:
            try:
                result = provider.lookup(ip_address)
                if result.country or result.city:
                    return result
            except Exception as exc:  # noqa: BLE001 - geo is best-effort; never fail a lead on it
                logger.warning("geo provider %s failed: %s", type(provider).__name__, type(exc).__name__)
                continue
        return GeoResult()

