"""Malformed protocol values must fail before tool dispatch."""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.mcp.server import mcp_server


@pytest.mark.parametrize("params", [None, [], False, 0, ""])
def test_falsey_non_object_params_are_invalid(params):
    response = mcp_server.handle_jsonrpc({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": params})
    assert response["error"]["code"] == -32602


@pytest.mark.parametrize("identifier", [True, False, [], {}, 1.5])
def test_invalid_request_id_is_never_echoed(identifier):
    response = mcp_server.handle_jsonrpc({"jsonrpc": "2.0", "id": identifier, "method": "ping"})
    assert response["error"]["code"] == -32600
    assert response["id"] is None


@pytest.mark.parametrize("query", ["", "x" * 16001])
def test_query_limits_match_rest_and_tool_boundaries(query):
    valid, _ = mcp_server.validate_tool_arguments("search_eu_ai_act_provisions", {"query": query})
    assert not valid
    with TestClient(app) as client:
        assert client.get("/api/v1/search", params={"q": query}).status_code == 422
