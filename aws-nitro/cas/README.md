# CAS EIF builds

The workflow bakes `chain-configs/cas/<chain>.json` and the selected committed
Espresso genesis into the enclave. Config changes, including the queue limit,
feed signer, verifier and genesis, require a new measured image and registration.
Runtime endpoint placeholders are supplied through Secrets Manager; AnyTrust
remains the configured DA provider for ApeChain.

## ApeChain mainnet preparation

The mainnet config targets namespace/chain `33139`, parent Arbitrum One (`42161`),
and sequencer inbox `0xE6a92Ae29E24C343eE66A2B3D3ECB783d65E4a3C`. It uses CAS verifier
`0xe20a8248419A3Cc4fC03e8c06bC9e812cbdC3475` and the ApeChain mainnet attestation
verifier URL committed in `key_manager`.

`streamer.max_full_queue_entries=10000` is the selected candidate, pending enclave
and end-to-end qualification. It exceeds twice the observed 60-minute peak of
4,592 messages (9,184 entries). The 20,000-entry setting remains a stress comparison
with additional outage headroom; it is not required by that hourly observation.
Four host-test cases with maximum-sized payloads passed. The largest observed
process RSS was approximately 341 MiB at 10,000 entries versus 654 MiB at 20,000.
These host measurements do not establish enclave memory or live recovery capacity.
Record enclave peak memory, queue occupancy, drain/catch-up behavior and
failure/restart results before approving the production limit.

To change the candidate, edit `streamer.max_full_queue_entries` in
`chain-configs/cas/apechain-mainnet.json` and the deployment repository's matching
public `chains/apechain-mainnet/image-config.json`. This parameter is measured:
changing it requires a fresh image build and measurement review.

The [mainnet checklist](https://app.notion.com/p/3ec2431b68e98050a43eeeba1517f82d),
updated December 7, provides feed signer
`0xe9bF3b7063F8Dbc226A6E1c1014Ec909f74Ed854`, now committed in
`trusted_sequencer_addresses`. Live `signatureV2` verification against this address
remains pending, and the checklist's signed-feed enable item is still unchecked.
Verify signed-feed operation before building the final measured image.

CAS `v0.1.2` at
`ghcr.io/espressosystems/chain-adjacent-service@sha256:b857447f596a11ed9b095b9f79fbbcfec0877b277c763328184874f726ef0a13`
is the reproduction baseline, not the final mainnet app image. Capacity testing
reproduced whole-buffer clones at 20,000 entries and 501 messages sent in one
WebSocket frame. The final image requires a new CAS release containing the
capacity fixes after their review and qualification; its version and digest are
pending. Do not substitute an unpublished version or reuse the baseline digest
as though it contained those fixes.

After live feed signature verification and capacity qualification, use these
workflow inputs:

| Input | Value |
| --- | --- |
| `chain` | `apechain-mainnet` |
| `cas_image_path` | Pending: immutable digest of the new CAS release containing the qualified capacity fixes |
| `genesis` | `mainnet` |
| `enforce_config` | `true` |
| `aws_region` | `us-east-2` |
| `aws_secret_id` | `cas/apechain-mainnet/config` |

The committed mainnet genesis has Espresso `chain_id=1` and 100 stake entries;
the workflow injects it before hashing. The rollup node compatibility target is
Nitro `3.12.4`; validate its full integration with CAS during qualification.
The mainnet CAS config must match the deployment repository's public
`chains/apechain-mainnet/image-config.json` before a final build. Keep runtime
override values and credentials outside both files.

After a qualified build, use `runner-image-pinned` from its `measurements.json`
for deployment, verify the recorded config and PCR0, and complete contract
registration before starting mainnet traffic. The current CAS deployment module
has no PCR0-bound KMS policy to update. A changed queue,
signer, trust input, genesis or build input requires a fresh build and review.

## Release identity and compatibility

CAS release and runner tags now use
`<chain>-cas<app-reference-hash>-cfg<config-hash>-r<run-id>-a<run-attempt>`.
The app and canonical config hash prefixes aid correlation; the run ID and attempt
keep every build unique, including config-only rebuilds and workflow reruns.
The config hash includes the injected genesis. Build enforcement and the workflow
attempt are also recorded in `measurements.json`.

CAS publishing creates a new draft release, uploads assets without replacement,
then publishes that draft only after all uploads succeed. A reused identity fails
rather than editing prior measurements or config assets. Failed asset uploads
leave an unpublished draft.
The runner is pushed first, its registry digest is resolved, and the release
records that immutable `runner-image-pinned` reference. A failed release publish
can leave an unreferenced runner tag; rerunning creates a new build identity.

Consumers that construct the old `<chain>-<cas-tag>` release or image name must
switch to the emitted release URL and `runner-image-pinned`. Existing releases
remain historical records. Nitro batch-poster and OP publishing retain their
existing naming and update behavior.
