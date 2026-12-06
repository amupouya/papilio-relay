from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Project:
    name: str | None = None
    package: str | None = None
    docs: str | None = None
    banner: str | None = None
