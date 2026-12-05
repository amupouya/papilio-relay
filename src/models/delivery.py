from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class DeliveryKey:
    kind: Literal["release", "pull_request"]
    repository_id: int
    event_id: int
