from dataclasses import dataclass, field, asdict


@dataclass
class ReproducibilityCard:
    code_available: str = "unknown"
    data_available: str = "unknown"
    model_available: str = "unknown"
    config_available: str = "unknown"
    license: str = "unknown"
    hardware_requirement: str = "unknown"
    reproducibility_level: str = "unknown"
    missing_assets: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


@dataclass
class PaperCard:
    paper_id: str
    title: str
    authors: list
    year: int | None
    date: str
    category: str
    url: str
    abstract: str
    problem: str = "unknown"
    motivation: str = "unknown"
    method: str = "unknown"
    dataset: list = field(default_factory=list)
    metric: list = field(default_factory=list)
    result: str = "unknown"
    limitation: str = "unknown"
    future_work: str = "unknown"
    code_url: str | None = None
    data_url: str | None = None
    model_url: str | None = None
    reproducibility: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)
