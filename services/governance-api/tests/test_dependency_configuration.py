"""Keep deployed dependency versions aligned with the audited configuration."""

import re
import shlex
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]


def test_runtime_dependency_audits_are_isolated_per_service():
    workflow = yaml.safe_load((ROOT / ".github/workflows/dependency-validation.yml").read_text())
    steps = workflow["jobs"]["validate"]["steps"]
    audit = next(step for step in steps if step.get("name") == "Audit pinned runtime dependencies")
    commands = [
        shlex.split(line)
        for line in audit["run"].replace("\\\n", "").splitlines()
        if "/bin/pip-audit" in line
    ]
    assert len(commands) == 2
    requirements = []
    for command in commands:
        assert command.count("-r") == 1
        requirements.append(command[command.index("-r") + 1])
        assert {"--strict", "--disable-pip", "--no-deps"} <= set(command)
        assert command[command.index("--vulnerability-service") + 1] == "osv"
    assert sorted(requirements) == [
        "services/governance-api/requirements.txt",
        "services/mock-telemetry/requirements.txt",
    ]


def test_collector_is_built_from_reviewed_components():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    collector = compose["services"]["otel-collector"]
    assert collector["build"]["context"] == "./services/otel-collector"
    assert "image" not in collector, "Do not replace the patched build with the upstream Contrib image"


def test_terraform_requires_an_explicit_collector_image():
    variables = (ROOT / "infra/variables.tf").read_text()
    image = re.search(r'variable "otel_collector_image"\s*\{([^}]*)\}', variables)
    assert image is not None
    assert "default" not in image.group(1), "Deployments must explicitly select the custom Collector image"
