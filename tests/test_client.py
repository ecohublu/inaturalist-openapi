from inaturalist_uploader.client import InaturalistClient


def test_extract_id_from_root_id() -> None:
    payload = {"id": 123}
    assert InaturalistClient.extract_id(payload) == 123


def test_extract_id_from_results_list() -> None:
    payload = {"results": [{"id": 456}]}
    assert InaturalistClient.extract_id(payload) == 456


def test_extract_id_returns_none_for_unknown_payload() -> None:
    payload = {"results": []}
    assert InaturalistClient.extract_id(payload) is None
