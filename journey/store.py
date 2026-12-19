"""Where a patient's record lives: a FHIR server (HAPI) or, without one, memory.

Both stores offer the same operations, so the journey reads and writes the
record the same way in either mode. Every write names the app that made it in
`meta.source`, so the record itself shows who wrote what. Standard library only.
"""
from __future__ import annotations

import copy
import json
import time
import urllib.error
import urllib.request

from .record import PATIENT_ID, SYNTHETIC_TAG

SOURCE_ROOT = "https://github.com/pushkarc20/"

FHIR_JSON = "application/fhir+json"


def http(method: str, url: str, body: dict | None = None, timeout: float = 30) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": FHIR_JSON if "/fhir" in url else "application/json",
                                          "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url} -> HTTP {e.code}: {e.read()[:500].decode(errors='replace')}") from None
    return json.loads(raw) if raw else {}


def wait_for(url: str, what: str, seconds: int = 300) -> None:
    deadline = time.time() + seconds
    while True:
        try:
            urllib.request.urlopen(url, timeout=5).read()
            return
        except Exception:  # noqa: BLE001 - any failure means "not up yet"
            if time.time() > deadline:
                raise RuntimeError(f"{what} did not come up at {url} within {seconds} s") from None
            time.sleep(3)


def stamp(resources: list[dict], source: str) -> list[dict]:
    """Copies of the resources with meta.source set to the app that wrote them."""
    out = []
    for r in resources:
        r = copy.deepcopy(r)
        r.setdefault("meta", {})["source"] = SOURCE_ROOT + source
        out.append(r)
    return out


def source_of(resource: dict) -> str:
    """The writer's short name, such as "caresignal". A FHIR server may add "#request-id"; it is dropped."""
    src = ((resource.get("meta") or {}).get("source") or "").split("#")[0]
    return src[len(SOURCE_ROOT):] if src.startswith(SOURCE_ROOT) else (src or "unknown")


class MemoryStore:
    """The record as a dict of resources, for runs without a FHIR server."""

    name = "in memory (no FHIR server)"

    def __init__(self, patient_id: str = PATIENT_ID) -> None:
        self.patient_id = patient_id
        self._res: dict[str, dict] = {}

    def put(self, resources: list[dict], source: str) -> None:
        for r in stamp(resources, source):
            self._res[f"{r['resourceType']}/{r['id']}"] = r

    def record(self) -> dict:
        return _collection(list(self._res.values()))


class FhirStore:
    """The record on a FHIR R4 server, written by transaction and read with Patient/$everything."""

    def __init__(self, base: str, patient_id: str = PATIENT_ID) -> None:
        self.base = base.rstrip("/")
        self.patient_id = patient_id
        self.name = f"FHIR server at {self.base}"

    def put(self, resources: list[dict], source: str) -> None:
        tx = {"resourceType": "Bundle", "type": "transaction", "entry": [
            {"resource": r, "request": {"method": "PUT", "url": f"{r['resourceType']}/{r['id']}"}}
            for r in stamp(resources, source)]}
        http("POST", self.base, tx)

    def record(self) -> dict:
        found, url = [], f"{self.base}/Patient/{self.patient_id}/$everything?_count=200"
        while url:
            page = http("GET", url)
            found += [e["resource"] for e in page.get("entry") or []]
            url = next((link["url"] for link in page.get("link") or [] if link.get("relation") == "next"), None)
        return _collection(found)


def _collection(resources: list[dict]) -> dict:
    """The shape the apps read: a collection Bundle tagged as synthetic, one entry per resource."""
    seen, entries = set(), []
    for r in resources:
        key = f"{r['resourceType']}/{r['id']}"
        if key not in seen:
            seen.add(key)
            entries.append({"fullUrl": key, "resource": r})
    return {"resourceType": "Bundle", "type": "collection", "meta": {"tag": [dict(SYNTHETIC_TAG)]},
            "entry": entries}


def resources(record: dict, rtype: str) -> list[dict]:
    return [e["resource"] for e in record["entry"] if e["resource"]["resourceType"] == rtype]
