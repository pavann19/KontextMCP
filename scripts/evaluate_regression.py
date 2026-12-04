"""Recheck source fidelity and the frozen question set in disposable local state."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kontext-regression-") as temporary:
        data = Path(temporary)
        for name in ("raw", "chunks"):
            shutil.copytree(ROOT/"data"/name, data/name)
        os.environ.update({
            "ENVIRONMENT": "test", "DATABASE_SCHEMA_MODE": "create",
            "DATA_DIR": str(data), "RAW_DATA_DIR": str(data/"raw"), "CHUNKS_DIR": str(data/"chunks"),
            "QDRANT_STORAGE_DIR": str(data/"qdrant"), "QDRANT_PREFER_LOCAL": "false", "QDRANT_HOST": "",
            "AUDIT_LOG_PATH": str(data/"audit.jsonl"), "DATABASE_URL": "sqlite:///"+(data/"records.db").as_posix(),
            "LANGFUSE_ENABLED": "false", "CORPUS_VARIANT": "curated", "SYNTHESIS_MODE": "extractive"
        })
        from app.db.seed_data import seed_database
        from app.db.session import engine
        from app.agent import nodes
        from app.agent.graph import run_agent_query
        from app.evaluation.source_fidelity import evaluate_source_fidelity
        from app.evaluation.evaluator import BenchmarkEvaluator
        from app.db.models import ComplianceAssessment
        from app.db.session import get_db_context
        from app.mcp.permissions import UserContext
        from app.mcp.tools import MCPToolImplementations
        seed_database()
        try:
            with get_db_context() as session:
                session.add(ComplianceAssessment(assessment_id="ASM-VISIBILITY-FIXTURE", system_id="SYS-CHAT-004",
                    auditor_id="fixture-auditor", auditor_name="Fixture auditor", assessment_type="internal_control",
                    findings="INTERNAL_ASSESSMENT_CANARY", status="conditional_pass", risk_score=5.0))
                session.commit()
            baseline_source = subprocess.check_output(["git", "show", "cbbbbe9:app/mcp/tools.py"], cwd=ROOT)
            baseline_namespace = {"__name__": "frozen_tool_reference"}
            exec(compile(baseline_source, "frozen_tool_reference.py", "exec"), baseline_namespace)
            visibility = {}
            identities = [("public_viewer", "public", 1, False), ("developer", "engineering", 2, False),
                          ("developer", "customer_service", 2, True), ("auditor", "audit", 3, True),
                          ("compliance_officer", "legal", 4, True), ("admin", "operations", 4, True)]
            for name, implementation in (("before", baseline_namespace["MCPToolImplementations"]), ("after", MCPToolImplementations)):
                rows = []
                for role, department, clearance, authorized in identities:
                    user = UserContext(username="fixture", role=role, department=department, clearance_level=clearance)
                    result = implementation.query_ai_system_compliance({"system_id": "SYS-CHAT-004"}, user)
                    serialized = result.content[0].text
                    payload = json.loads(serialized)
                    details_exposed = "INTERNAL_ASSESSMENT_CANARY" in serialized
                    count_exposed = payload.get("assessments_count") is not None
                    rows.append({"role": role, "department": department, "authorized": authorized,
                                 "details_exposed": details_exposed, "count_exposed": count_exposed})
                visibility[name] = {"cases": len(rows),
                                    "unauthorized_disclosure_cases": sum(not row["authorized"] and (row["details_exposed"] or row["count_exposed"]) for row in rows),
                                    "authorized_read_cases_passed": sum(row["authorized"] and row["details_exposed"] and row["count_exposed"] for row in rows),
                                    "results": rows}
            fidelity = evaluate_source_fidelity()
            source = ROOT/"data/evaluation/heldout_v1.json"
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if digest != (source.with_suffix(".sha256")).read_text().strip():
                raise ValueError("Frozen evaluation dataset digest changed")
            dataset = json.loads(source.read_text(encoding="utf-8"))
            results = []
            for item in dataset["items"]:
                state = run_agent_query(item["query"], target_language=item["language"])
                matches = any(BenchmarkEvaluator._matches_expected_article(c["article_id"], item["expected_article_id"])
                              for c in state.citations)
                results.append({"id": item["id"], "expected_article_returned": matches,
                                "grounding_status": state.grounding_status})
            holdout = {"dataset_sha256": digest, "queries": len(results),
                       "expected_article_returned": sum(row["expected_article_returned"] for row in results),
                       "source_verified_answers": sum(row["grounding_status"] == "SOURCE_VERIFIED" for row in results),
                       "limitation": "Previously inspected fixed questions with software-authored expectations; not a new independent holdout or legal accuracy measurement.",
                       "results": results}
        finally:
            if nodes._hybrid_retriever:
                nodes._hybrid_retriever.dense.client.close()
            engine.dispose()
    for filename, report in (("source-fidelity.json", fidelity), ("fixed-question-regression.json", holdout),
                             ("assessment-visibility.json", visibility)):
        (args.output_dir/filename).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"source_fidelity_status": fidelity["status"],
                      "queries": fidelity["evaluation_queries"], "excerpt_answers": fidelity["answers_with_excerpts"],
                      "source_fidelity_failures": fidelity["source_fidelity_failures"],
                      "expected_article_rate": fidelity["expected_article_returned_rate_all_queries"],
                      "fixed_question_matches": holdout["expected_article_returned"], "fixed_questions": holdout["queries"]}))


if __name__ == "__main__":
    main()
