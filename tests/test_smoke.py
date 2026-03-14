from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_readme_exists_and_has_required_sections():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "## GitHub Actions" in readme
    assert "## 分支保护与协作规范" in readme


def test_github_workflows_exist():
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()
    assert (ROOT / ".github" / "workflows" / "cd.yml").exists()
