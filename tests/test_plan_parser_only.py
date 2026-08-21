from plan_parser import parse_plan_tasks, normalize_tasks_markdown


def test_exact_qwen_markdown_plan():
    raw = """
## 1. Define Requirements
## 2. RAG Research
## 3. Design Architecture
## 4. Implement Basic Functionality
## 5. Implement Error Handling
## 6. Write Unit Tests
## 7. Implement User Interface
## 8. Integrate Testing
## 9. Debug and Fix Issues
## 10. Perform Integration Testing
## 11. Final Verification
## 12. Document the Script
## 13. Review the Script
## 14. Test the Script in Different Environments
## 15. Finalize the Script
"""
    tasks = parse_plan_tasks(raw)
    assert len(tasks) == 15
    assert tasks[0] == (1, "Define Requirements")
    assert tasks[-1][0] == 15


def test_canonical_tasks_file():
    raw = "\n".join(
        f"- [ ] Adım {i}: Task {i}" for i in range(1, 11)
    )
    tasks = parse_plan_tasks(raw)
    assert len(tasks) == 10


def test_normalization():
    raw = "\n".join(f"{i}. Task {i}" for i in range(1, 11))
    result = normalize_tasks_markdown("goal", raw)
    assert result is not None
    assert "- [ ] Adım 1: Task 1" in result
    assert "- [ ] Adım 10: Task 10" in result
