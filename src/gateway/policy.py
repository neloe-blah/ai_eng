"""Load the YAML policy strictly and evaluate tool calls against it."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from gateway.models import Policy

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[2] / "policy.yaml"


class PolicyError(ValueError):
    """Raised when the policy file is missing, malformed or has unknown settings."""


def load_policy(path: Path = DEFAULT_POLICY_PATH) -> Policy:
    """Read and validate the policy file; any problem is a startup error."""
    try:
        raw_policy = yaml.safe_load(path.read_text(encoding="utf-8"))
        return Policy.model_validate(raw_policy)
    except (OSError, yaml.YAMLError, ValidationError) as error:
        raise PolicyError(f"invalid policy file {path}: {error}") from error
