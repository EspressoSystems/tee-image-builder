# tee-image-builder

Build AWS Nitro Enclave runner images for CAS and OP integrations.

## Setup

Install the repository's formatting and credential-check hooks:

```bash
.githooks/install.sh
```

## Build pipelines

| Workload | Workflow | Configuration |
| --- | --- | --- |
| CAS | [cas.yml](.github/workflows/cas.yml) | [chain-configs/cas/](chain-configs/cas/) |
| OP | [nitro-op-poster.yml](.github/workflows/nitro-op-poster.yml) | [chain-configs/op/](chain-configs/op/) |

The legacy Arb poster pipeline remains pending its separate retirement.
ApeChain uses the CAS configuration.

See the [CAS build guide](aws-nitro/cas/README.md) or
[OP build guide](aws-nitro/op/README.md) for the required inputs.

Published releases contain the measurements and committed configuration. Use the
emitted runner digest when deploying; each CAS build has a unique release identity.
Deployment pins and infrastructure settings belong in the deployment repository.
