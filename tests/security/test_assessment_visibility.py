"""Public registry access must not disclose internal assessment fields or counts."""
import json
import uuid
import pytest
from app.db.models import ComplianceAssessment
from app.db.session import get_db_context
from app.mcp.permissions import UserContext
from app.mcp.server import mcp_server


@pytest.fixture
def internal_assessment():
    identifier = "ASM-BOUNDARY-" + uuid.uuid4().hex[:12]
    with get_db_context() as session:
        session.add(ComplianceAssessment(assessment_id=identifier, system_id="SYS-CHAT-004",
                    auditor_id="fixture-auditor", auditor_name="Fixture auditor", assessment_type="internal_control",
                    findings="INTERNAL_ASSESSMENT_CANARY", status="conditional_pass", risk_score=5.0))
        session.commit()
    yield identifier
    with get_db_context() as session:
        session.query(ComplianceAssessment).filter_by(assessment_id=identifier).delete()
        session.commit()


@pytest.mark.parametrize("role,department,clearance,visible", [
    ("public_viewer", "public", 1, False), ("developer", "engineering", 2, False),
    ("developer", "customer_service", 2, True), ("auditor", "internal_audit", 3, True),
    ("compliance_officer", "legal", 4, True), ("admin", "operations", 4, True),
])
def test_assessment_visibility_is_independent_of_public_registry_access(internal_assessment, role, department, clearance, visible):
    user = UserContext(username="visibility-fixture", role=role, department=department, clearance_level=clearance)
    result = mcp_server.call_tool("query_ai_system_compliance", {"system_id": "SYS-CHAT-004"}, user=user)
    assert not result.isError
    data = json.loads(result.content[0].text)
    assert data["is_public_registry"]
    assert data["assessments_visible"] == visible
    if visible:
        assert any(row["assessment_id"] == internal_assessment for row in data["assessments"])
    else:
        assert "INTERNAL_ASSESSMENT_CANARY" not in result.content[0].text
        assert data["assessments"] == []
        assert data["assessments_count"] is None
