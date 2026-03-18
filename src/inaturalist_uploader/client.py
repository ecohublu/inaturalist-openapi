from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx


class InaturalistClient:
    def __init__(self, base_url: str, access_token: str, timeout_seconds: int = 30):
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=timeout_seconds,
        )

    def close(self) -> None:
        self._client.close()

    def create_observation(
        self,
        *,
        observed_at: str,
        latitude: str | None,
        longitude: str | None,
        species_guess: str | None,
        description: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "observation": {
                "observed_on_string": observed_at,
                "species_guess": species_guess,
                "description": description,
            }
        }
        if latitude and longitude:
            payload["observation"]["latitude"] = latitude
            payload["observation"]["longitude"] = longitude

        response = self._client.post("/observations", json=payload)
        response.raise_for_status()
        return response.json()

    def upload_photo(self, *, observation_id: int, file_path: Path) -> dict[str, Any]:
        with file_path.open("rb") as handle:
            response = self._client.post(
                "/observation_photos",
                files={"file": (file_path.name, handle)},
                data={"observation_photo[observation_id]": str(observation_id)},
            )
        response.raise_for_status()
        return response.json()

    def add_observation_to_project(self, *, project_id: int, observation_id: int) -> dict[str, Any]:
        response = self._client.post(
            f"/projects/{project_id}/add",
            json={"observation_id": observation_id},
        )
        response.raise_for_status()
        return response.json()

    def get_project(self, project_id: int) -> dict[str, Any]:
        response = self._client.get(f"/projects/{project_id}")
        response.raise_for_status()
        return response.json()

    @staticmethod
    def extract_id(payload: dict[str, Any]) -> int | None:
        if isinstance(payload.get("id"), int):
            return payload["id"]
        results = payload.get("results")
        if isinstance(results, list) and results:
            first = results[0]
            if isinstance(first, dict) and isinstance(first.get("id"), int):
                return first["id"]
        return None

    @staticmethod
    def dump_payload(payload: dict[str, Any]) -> str:
        return json.dumps(payload, ensure_ascii=True, sort_keys=True)
