"""Library members and membership tiers."""

from dataclasses import dataclass

TIER_LOAN_LIMITS = {"standard": 5, "student": 8, "staff": 12}


@dataclass
class Member:
    member_id: str
    name: str
    tier: str = "standard"

    def loan_limit(self) -> int:
        return TIER_LOAN_LIMITS[self.tier]
