import asyncio
import json
from pathlib import Path

from app.research_controller import ResearchController
from app.config import get_settings
from app.store import LocalStore
from app.schemas import ChatRequest

OUT = Path("../smoke_capture_after_gap_correctness.txt").resolve()

async def main():
    settings = get_settings()
    store = LocalStore(settings.sqlite_file)
    controller = ResearchController(settings, store)

    req = ChatRequest(
        message="What are the Kenyan legal authorities on procedural fairness in employment termination?",
        session_id="smoke",
        kenya_legal_mode=True,
        strict_mode=True,
    )

    events = []
    with OUT.open("w", encoding="utf-8") as f:
        async for ev in controller.run(req):
            events.append(ev)
            f.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n")

    # Now run checks
    report = {}
    # 1. Event order and sequence
    report["run_started_first"] = False
    report["monotonic_sequence"] = True
    report["shared_stream_run_id"] = None

    if events:
        # run_started first event check
        if events[0].get("type") == "run_started":
            report["run_started_first"] = True
        # sequences monotonic
        run_id = events[0].get("run_id")
        report["shared_stream_run_id"] = run_id
        seqs = [e.get("sequence") for e in events if e.get("run_id") == run_id]
        if any(s is None for s in seqs):
            report["monotonic_sequence"] = False
        else:
            report["monotonic_sequence"] = seqs == sorted(seqs) and len(seqs) == len(set(seqs))

    # 2. Answer-token visibility
    tokens = [e for e in events if e.get("type") == "answer_token"]
    report["answer_tokens_count"] = len(tokens)
    report["answer_token_public"] = any(t.get("visibility") == "public" for t in tokens)

    # 3. Source lifecycle
    source_rejected = [e for e in events if e.get("type") == "source_rejected"]
    source_not_selected = [e for e in events if e.get("type") == "source_not_selected"]
    source_unreadable = [e for e in events if e.get("type") == "source_unreadable"]
    report["source_rejected_count"] = len(source_rejected)
    report["source_not_selected_count"] = len(source_not_selected)
    report["source_unreadable_count"] = len(source_unreadable)
    # Check high-trust Kenya sources in source_rejected
    bad_high_trust_rejected = []
    for e in source_rejected:
        payload = e.get("payload", {})
        url = payload.get("url", "")
        qlabel = payload.get("quality_label", "")
        if qlabel.startswith("High trust") and ("kenyalaw.org" in url or "new.kenyalaw.org" in url or ".go.ke" in url):
            bad_high_trust_rejected.append(e)
    report["bad_high_trust_rejected_count"] = len(bad_high_trust_rejected)

    # 4. Gap lifecycle
    gaps_opened = [e for e in events if e.get("type") == "gap_opened"]
    gaps_filled = [e for e in events if e.get("type") == "gap_filled"]
    gaps_unresolved = [e for e in events if e.get("type") == "gap_unresolved"]
    # ensure unresolved emitted before basis_assessed
    basis_idx = next((i for i, e in enumerate(events) if e.get("type") == "basis_assessed"), None)
    gap_unresolved_before_basis = False
    if basis_idx is not None:
        gap_unresolved_before_basis = any(i < basis_idx for i, e in enumerate(events) if e.get("type") == "gap_unresolved")
    report["gaps_opened"] = len(gaps_opened)
    report["gaps_filled"] = len(gaps_filled)
    report["gaps_unresolved"] = len(gaps_unresolved)
    report["gap_unresolved_before_basis"] = gap_unresolved_before_basis

    # 5. Basis assessment
    basis = [e for e in events if e.get("type") == "basis_assessed"]
    if basis:
        payload = basis[-1].get("payload", {})
        report["basis_has_filled_critical_gaps"] = bool(payload.get("filled_critical_gaps"))
        report["basis_has_unresolved_critical_gaps"] = bool(payload.get("unresolved_critical_gaps"))
        report["basis_strength"] = payload.get("basis_strength")
    else:
        report["basis_has_filled_critical_gaps"] = None
        report["basis_has_unresolved_critical_gaps"] = None
        report["basis_strength"] = None

    # 6. Kenya-mode follow-up filtering: look for recovery_attempted on non-Kenya domains
    recovery_attempted = [e for e in events if e.get("type") == "recovery_attempted"]
    non_kenya_recovery = []
    for e in recovery_attempted:
        url = e.get("payload", {}).get("url", "")
        if url and not ("kenyalaw.org" in url or "new.kenyalaw.org" in url or ".go.ke" in url):
            non_kenya_recovery.append(url)
    report["non_kenya_recovery_attempts"] = non_kenya_recovery

    # 7. Final answer
    final_answer = any(e.get("type") == "run_finished" for e in events)
    report["final_answer_produced"] = final_answer
    # If basis event present, ensure it discloses unresolved gaps
    report["basis_discloses_unresolved"] = None
    if basis:
        payload = basis[-1].get("payload", {})
        report["basis_discloses_unresolved"] = bool(payload.get("unresolved_critical_gaps"))

    # Print concise report
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
