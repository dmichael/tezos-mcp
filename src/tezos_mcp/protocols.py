"""Tezos protocol amendment history and metadata."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Protocol:
    """A Tezos protocol amendment."""

    number: int
    name: str
    hash_prefix: str
    date: str  # YYYY-MM activation date
    features: list[str]
    dir_name: str  # Directory name in src/proto_*

    @property
    def proto_dir(self) -> str:
        """Return the protocol directory path relative to the Octez repo."""
        return f"src/{self.dir_name}/lib_protocol"


# Complete protocol amendment history
# Sources: docs.tezos.com/architecture/governance/amendment-history
PROTOCOLS: list[Protocol] = [
    Protocol(
        number=1,
        name="athens",
        hash_prefix="Pt24m4xiP",
        date="2019-05",
        features=["increased gas limit", "reduced roll size to 8000 tez"],
        dir_name="proto_004_Pt24m4xiP",
    ),
    Protocol(
        number=2,
        name="babylon",
        hash_prefix="PsBABY5HQ",
        date="2019-10",
        features=["emmy+ consensus", "michelson enhancements", "account model changes"],
        dir_name="proto_005_PsBABY5HQ",
    ),
    Protocol(
        number=3,
        name="carthage",
        hash_prefix="PsCARTHA",
        date="2020-03",
        features=["30% gas increase", "improved reward formulas"],
        dir_name="proto_006_PsCARTHA",
    ),
    Protocol(
        number=4,
        name="delphi",
        hash_prefix="PsDELPH1",
        date="2020-11",
        features=["enhanced michelson interpreter", "4x storage cost reduction"],
        dir_name="proto_007_PsDELPH1",
    ),
    Protocol(
        number=5,
        name="edo",
        hash_prefix="PtEdo2Zk",
        date="2021-02",
        features=["sapling privacy", "bls12-381", "tickets"],
        dir_name="proto_008_PtEdo2Zk",
    ),
    Protocol(
        number=6,
        name="florence",
        hash_prefix="PsFLoren",
        date="2021-05",
        features=["2x operation size", "10x gas arithmetic speedup", "depth-first execution"],
        dir_name="proto_009_PsFLoren",
    ),
    Protocol(
        number=7,
        name="granada",
        hash_prefix="PtGRANAD",
        date="2021-08",
        features=["emmy* (30s blocks)", "liquidity baking", "3-6x gas reduction"],
        dir_name="proto_010_PtGRANAD",
    ),
    Protocol(
        number=8,
        name="hangzhou",
        hash_prefix="PtHangz2",
        date="2021-12",
        features=["timelock encryption", "views", "global constants", "context flattening"],
        dir_name="proto_011_PtHangz2",
    ),
    Protocol(
        number=9,
        name="ithaca",
        hash_prefix="Psithaca",
        date="2022-04",
        features=["tenderbake consensus", "stake-based rewards", "minimum stake 6000 tez"],
        dir_name="proto_012_Psithaca",
    ),
    Protocol(
        number=10,
        name="jakarta",
        hash_prefix="PtJakart",
        date="2022-06",
        features=["transaction optimistic rollups", "improved sapling", "liquidity baking toggle"],
        dir_name="proto_013_PtJakart",
    ),
    Protocol(
        number=11,
        name="kathmandu",
        hash_prefix="PtKathma",
        date="2022-09",
        features=["pipelined validation", "vdf randomness", "event logging"],
        dir_name="proto_014_PtKathma",
    ),
    Protocol(
        number=12,
        name="lima",
        hash_prefix="PtLimaPt",
        date="2022-12",
        features=["consensus keys for bakers", "ticket ownership tracking"],
        dir_name="proto_015_PtLimaPt",
    ),
    Protocol(
        number=13,
        name="mumbai",
        hash_prefix="PtMumbai",
        date="2023-03",
        features=["smart rollups on mainnet", "15s block time", "ticket transfers"],
        dir_name="proto_016_PtMumbai",
    ),
    Protocol(
        number=14,
        name="nairobi",
        hash_prefix="PtNaworb",  # Nairobi's actual hash prefix
        date="2023-06",
        features=[
            "up to 8x throughput",
            "gas model optimization",
            "endorsements renamed to attestations",
        ],
        dir_name="proto_017_PtNairob",
    ),
    Protocol(
        number=15,
        name="oxford",
        hash_prefix="ProxfordY",
        date="2024-02",
        features=[
            "refined proof of stake",
            "slashing",
            "private smart rollups",
            "re-enabled timelocks",
        ],
        dir_name="proto_018_Proxford",
    ),
    Protocol(
        number=16,
        name="paris",
        hash_prefix="PtParisB",
        date="2024-06",
        features=[
            "10s block time",
            "data availability layer (DAL)",
            "adaptive issuance",
        ],
        dir_name="proto_019_PtParisB",
    ),
    Protocol(
        number=17,
        name="quebec",
        hash_prefix="PsQuebec",
        date="2025-01",
        features=[
            "8s block time",
            "16s finality",
            "adaptive max issuance",
            "9x external stake limit",
        ],
        dir_name="proto_020_PsQuebec",
    ),
    Protocol(
        number=18,
        name="rio",
        hash_prefix="PsRio",
        date="2025-05",
        features=[
            "DAL node rewards",
            "1-day cycles",
            "stricter baker inactivity thresholds",
        ],
        dir_name="proto_021_PsRio",
    ),
    Protocol(
        number=19,
        name="seoul",
        hash_prefix="PsSeoul",
        date="2025-09",
        features=[
            "native multisig (tz4)",
            "aggregated attestations",
            "bls signatures",
            "open unstake finalization",
        ],
        dir_name="proto_022_PsSeoul",
    ),
    Protocol(
        number=20,
        name="tallinn",
        hash_prefix="PsTallin",
        date="2026-01",
        features=[
            "6s block time",
            "universal baker attestation",
            "address indexing registry",
        ],
        dir_name="proto_023_PsTallin",
    ),
]

# Lookup tables
_BY_NAME: dict[str, Protocol] = {p.name: p for p in PROTOCOLS}
_BY_NUMBER: dict[int, Protocol] = {p.number: p for p in PROTOCOLS}

# All valid protocol names for input validation
PROTOCOL_NAMES: list[str] = [p.name for p in PROTOCOLS] + ["alpha"]

CURRENT_PROTOCOL_NAME = "tallinn"


def get_current_protocol() -> Protocol:
    """Return the current mainnet protocol."""
    return _BY_NAME[CURRENT_PROTOCOL_NAME]


def list_protocols() -> list[Protocol]:
    """Return all protocols in chronological order."""
    return list(PROTOCOLS)


def get_protocol_by_name(name: str) -> Protocol | None:
    """Lookup a protocol by its name (case-insensitive)."""
    return _BY_NAME.get(name.lower())


def get_protocol_by_number(number: int) -> Protocol | None:
    """Lookup a protocol by its number."""
    return _BY_NUMBER.get(number)


def get_recent_protocol_dirs(depth: int = 3) -> list[str]:
    """Return proto directory names for the most recent N protocols plus alpha.

    Used to determine which protocol directories to index via sparse checkout.
    """
    recent = PROTOCOLS[-depth:]
    dirs = [p.dir_name for p in recent]
    dirs.append("proto_alpha")
    return dirs
