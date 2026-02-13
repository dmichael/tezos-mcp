"""Curated Tezos domain knowledge and expert interpretations."""

GUIDANCE_DB: dict[str, dict] = {
    "baking": {
        "topic": "Baking (Block Production)",
        "summary": (
            "Baking is Tezos's term for block production. Bakers are validators who create "
            "and sign new blocks. Any account with sufficient stake (currently 6,000 tez) can "
            "become a baker. Baking rights are assigned randomly each cycle, weighted by stake."
        ),
        "key_points": [
            "Bakers produce blocks and earn block rewards + fees",
            "Attesters (formerly endorsers) validate blocks and earn attestation rewards",
            "Rights are assigned per-level based on staking balance",
            "Bakers must run octez-baker alongside octez-node",
            "Consensus keys (Lima+) allow separating baking key from funds key",
            "Current block time: 6s (Tallinn), finality: ~12s",
        ],
        "gotchas": [
            "Double-baking (signing two blocks at same level) leads to slashing",
            "Double-attestation also leads to slashing (Oxford+)",
            "Baker inactivity causes loss of future baking rights",
            "Deposits are frozen proportional to staking balance",
        ],
        "references": [
            "docs.tezos.com/architecture/proof-of-stake",
            "octez.tezos.com/docs/active/proof_of_stake.html",
        ],
    },
    "delegation": {
        "topic": "Delegation (Liquid Proof of Stake)",
        "summary": (
            "Tezos uses Liquid Proof of Stake where token holders can delegate their tez "
            "to a baker without transferring ownership. Delegated tez remain liquid — they "
            "can be spent or moved at any time. Delegation increases a baker's staking power "
            "and thus their baking/attestation rights."
        ),
        "key_points": [
            "Delegated tez are NOT locked or frozen",
            "Delegators share in baker rewards (baker sets their own fee)",
            "Delegation takes effect after a delay (~2 cycles)",
            "Delegators face NO slashing risk (only explicit stakers do)",
            "One account delegates to exactly one baker at a time",
            "Over-delegation: baker may not have enough deposit to cover all delegated stake",
        ],
        "gotchas": [
            "Delegation rewards are lower than explicit staking rewards (~1/3)",
            "Baker performance directly affects delegator returns",
            "Some bakers may not pay out rewards reliably",
        ],
        "references": [
            "docs.tezos.com/using/delegating",
            "opentezos.com/tezos-basics/liquid-proof-of-stake/",
        ],
    },
    "staking": {
        "topic": "Explicit Staking (Oxford+)",
        "summary": (
            "Since Oxford (2024), Tezos supports explicit staking where delegators can opt "
            "to stake their tez as part of a baker's security deposit. Staked tez earn ~3x "
            "the rewards of simple delegation but are subject to slashing risk. This creates "
            "a spectrum: delegate (liquid, lower rewards) vs stake (locked, higher rewards)."
        ),
        "key_points": [
            "Stakers earn ~3x delegation rewards",
            "Staked tez are frozen and subject to slashing",
            "Unstaking has a delay period (~4 cycles)",
            "Baker's external staking capacity is limited (9x own stake since Quebec)",
            "Stakers share proportionally in the baker's deposit obligations",
            "Open unstake finalization available since Seoul",
        ],
        "gotchas": [
            "Slashing affects stakers proportionally if baker misbehaves",
            "Unstaking delay means funds are not immediately liquid",
            "Baker must explicitly accept external stakers",
        ],
        "references": [
            "docs.tezos.com/using/staking",
            "octez.tezos.com/docs/active/staking.html",
        ],
    },
    "tenderbake": {
        "topic": "Tenderbake Consensus",
        "summary": (
            "Tenderbake (activated in Ithaca, 2022) is Tezos's consensus algorithm, inspired "
            "by Tendermint/PBFT. It provides deterministic finality — once a block has 2/3+ "
            "attestations, it is final and cannot be reverted. This replaced the earlier Emmy* "
            "probabilistic finality model."
        ),
        "key_points": [
            "Deterministic finality (2-block finality, currently ~12s)",
            "Committee of attesters selected randomly per level, weighted by stake",
            "Each level proceeds in rounds; round 0 has the designated baker",
            "If round 0 baker fails, round 1 baker takes over (different baker)",
            "Attestations (formerly endorsements) from 2/3+ committee required",
            "Block time: 6s (Tallinn), was 10s (Paris), 15s (Mumbai), 30s (Granada)",
        ],
        "gotchas": [
            "Finality is deterministic but takes 2 blocks (not instant)",
            "Network partitions can stall the chain (safety over liveness)",
            "High attestation participation needed for chain progress",
        ],
        "references": [
            "octez.tezos.com/docs/active/consensus.html",
            "docs.tezos.com/architecture/consensus",
        ],
    },
    "governance": {
        "topic": "On-Chain Governance",
        "summary": (
            "Tezos has a unique self-amendment mechanism where protocol upgrades are proposed "
            "and voted on entirely on-chain. This avoids hard forks — the node's shell/protocol "
            "separation allows seamless protocol swaps after successful votes."
        ),
        "key_points": [
            "5 voting periods: Proposal → Exploration → Cooldown → Promotion → Adoption",
            "Each period lasts ~2 weeks (5 cycles)",
            "Bakers vote proportional to their staking power",
            "Supermajority (80%) needed in Exploration and Promotion",
            "Quorum requirements prevent low-participation attacks",
            "Protocol injection: new protocol code is literally injected into the node",
            "20+ successful amendments since 2019 (Athens through Tallinn)",
        ],
        "gotchas": [
            "Only bakers vote — delegators do not have direct voting power",
            "Rejected proposals are common (Brest, Carthage v1 were rejected)",
            "Adoption period gives bakers time to update before activation",
        ],
        "references": [
            "docs.tezos.com/architecture/governance",
            "docs.tezos.com/architecture/governance/amendment-history",
        ],
    },
    "smart_rollups": {
        "topic": "Smart Rollups (Enshrined L2)",
        "summary": (
            "Smart Rollups are Tezos's enshrined optimistic rollup solution, available since "
            "Mumbai (2023). They are built into the protocol itself (not a separate contract). "
            "Rollups execute arbitrary computations off-chain with fraud proofs ensuring "
            "correctness. Etherlink is the primary EVM-compatible Smart Rollup."
        ),
        "key_points": [
            "Enshrined (protocol-native), not deployed as smart contracts",
            "Optimistic: results are assumed correct unless challenged",
            "Fraud proofs via interactive refutation game",
            "Support WASM execution (any language compiling to WASM)",
            "Inbox: L1 messages are posted to the rollup's inbox",
            "Outbox: Rollup can execute L1 operations (withdrawals)",
            "Etherlink: production EVM rollup running on Smart Rollups",
        ],
        "gotchas": [
            "Challenge period creates withdrawal delay (~2 weeks)",
            "Rollup operators must run dedicated octez-smart-rollup-node",
            "Private Smart Rollups available since Oxford (permissioned operator set)",
        ],
        "references": [
            "docs.tezos.com/architecture/smart-rollups",
            "octez.tezos.com/docs/active/smart_rollups.html",
        ],
    },
    "dal": {
        "topic": "Data Availability Layer (DAL)",
        "summary": (
            "The DAL is a companion P2P network launched in Paris (2024) that provides ~0.5 MB/s "
            "of data bandwidth for Smart Rollups, compared to ~32 KB/s on L1. Bakers attest to "
            "data availability as part of their block attestation duties. DAL node operators "
            "receive rewards since Rio."
        ),
        "key_points": [
            "Separate P2P network for data availability (not on L1)",
            "~15x more bandwidth than L1 alone",
            "Data is erasure-coded and distributed across DAL nodes",
            "Bakers attest to slot availability alongside block attestation",
            "Smart Rollups subscribe to DAL slots to receive data",
            "DAL node rewards introduced in Rio protocol",
            "Run via octez-dal-node alongside octez-node",
        ],
        "gotchas": [
            "DAL is opt-in for bakers (must run DAL node separately)",
            "Data is not stored permanently — only available for a limited period",
            "Attestation threshold must be met for data to be considered available",
        ],
        "references": [
            "docs.tezos.com/architecture/data-availability-layer",
            "octez.tezos.com/docs/shell/dal_overview.html",
        ],
    },
    "michelson": {
        "topic": "Michelson (Smart Contract Language)",
        "summary": (
            "Michelson is Tezos's native, low-level, stack-based smart contract language. All "
            "smart contracts on Tezos execute as Michelson. Higher-level languages (SmartPy, "
            "LIGO, Archetype) compile down to Michelson. It was designed for formal verification."
        ),
        "key_points": [
            "Stack-based (like Forth, unlike EVM which is also stack-based but different)",
            "Strongly typed with a rich type system",
            "Designed for formal verification and static analysis",
            "Contracts have: parameter type, storage type, and code",
            "Supports: maps, big_maps, lambdas, tickets, views, events",
            "No loops — recursion via LOOP/ITER instructions",
            "Higher-level languages: SmartPy (Python), LIGO (JS/OCaml), Archetype (DSL)",
        ],
        "gotchas": [
            "Michelson is NOT meant to be hand-written for complex contracts",
            "big_map: lazy storage (cheaper), map: eager storage (more expensive)",
            "Gas costs vary significantly by instruction",
            "Entrypoints provide the external API (like Solidity function selectors)",
        ],
        "references": [
            "octez.tezos.com/docs/active/michelson.html",
            "opentezos.com/michelson/",
        ],
    },
    "fa2": {
        "topic": "FA2 Token Standard (TZIP-012)",
        "summary": (
            "FA2 (TZIP-012) is the primary token standard on Tezos, analogous to ERC-1155 on "
            "Ethereum. It's a unified interface supporting fungible tokens, NFTs, and multi-asset "
            "contracts. FA2 replaced the earlier FA1/FA1.2 standards."
        ),
        "key_points": [
            "Multi-asset: single contract can hold fungible, non-fungible, and semi-fungible tokens",
            "Standard entrypoints: transfer, balance_of, update_operators",
            "Operators: approved addresses that can transfer on behalf of owners",
            "No approve/transferFrom pattern (unlike ERC-20) — uses operator model instead",
            "Metadata via TZIP-016 (contract metadata) and TZIP-021 (rich/NFT metadata)",
            "Widely adopted: objkt.com NFTs, wrapped tokens, DeFi protocols all use FA2",
        ],
        "gotchas": [
            "FA2 is intentionally minimal — many behaviors are left to implementation",
            "Transfer semantics can vary (some implementations allow self-transfer only)",
            "Legacy FA1.2 tokens still exist and are wrapped for DeFi compatibility",
        ],
        "references": [
            "gitlab.com/tezos/tzip/-/blob/master/proposals/tzip-12/tzip-12.md",
            "docs.tezos.com/architecture/tokens/FA2",
        ],
    },
    "adaptive_issuance": {
        "topic": "Adaptive Issuance",
        "summary": (
            "Adaptive issuance (Paris, 2024) dynamically adjusts the tez issuance rate based "
            "on the fraction of tez staked/delegated. When more tez is staked, issuance "
            "decreases; when less is staked, issuance increases. This creates a market-driven "
            "equilibrium for staking participation."
        ),
        "key_points": [
            "Issuance rate adjusts based on staking ratio (staked / total supply)",
            "Target: ~50% of supply staked for optimal security/liquidity balance",
            "Higher staking → lower issuance (rewards decrease, encouraging unstaking)",
            "Lower staking → higher issuance (rewards increase, encouraging staking)",
            "Replaces fixed issuance schedule from earlier protocols",
            "Adaptive max issuance caps introduced in Quebec",
        ],
        "gotchas": [
            "Short-term APY can fluctuate as staking ratio changes",
            "Transition from fixed to adaptive caused temporary reward volatility",
            "Delegators are affected indirectly through baker reward changes",
        ],
        "references": [
            "octez.tezos.com/docs/active/adaptive_issuance.html",
            "docs.tezos.com/architecture/tokens/tez",
        ],
    },
    "slashing": {
        "topic": "Slashing (Double Baking/Attestation Penalties)",
        "summary": (
            "Slashing in Tezos penalizes bakers who sign conflicting blocks or attestations "
            "at the same level. Since Oxford (2024), penalties have been refined and explicit "
            "stakers also share in slashing risk proportional to their stake."
        ),
        "key_points": [
            "Double-baking: signing two different blocks at the same level",
            "Double-attestation: signing two different attestations at the same level",
            "Evidence submitted by accusers (octez-accuser daemon)",
            "Penalty: forfeiture of frozen deposits (amount varies by protocol)",
            "Explicit stakers are slashed proportionally alongside their baker",
            "Simple delegators are NOT slashed (only lose future rewards from that baker)",
            "Accuser who submits evidence receives a reward",
        ],
        "gotchas": [
            "Slashing can happen even due to operational errors (misconfigured redundancy)",
            "Running multiple baker instances on the same key is the primary risk",
            "Penalty severity has increased with protocol upgrades",
        ],
        "references": [
            "octez.tezos.com/docs/active/slashing.html",
            "docs.tezos.com/architecture/proof-of-stake",
        ],
    },
}


def get_expert_guidance(topic: str) -> dict | None:
    """Look up curated guidance for a topic."""
    key = topic.lower().strip().replace(" ", "_").replace("-", "_")
    return GUIDANCE_DB.get(key)


def list_guidance_topics() -> list[str]:
    """Return all available guidance topic keys."""
    return sorted(GUIDANCE_DB.keys())
