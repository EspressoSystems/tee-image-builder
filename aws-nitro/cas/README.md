# CAS enclave images

[`cas.yml`](../../.github/workflows/cas.yml) builds a runner from an approved
CAS application image, the chain's config, and the selected Espresso genesis.

## Build

1. Keep `chain-configs/cas/<chain>.json` aligned with the deployment repository's
   `chains/<chain>/image-config.json`.
2. Select the Espresso network with `genesis=mainnet` or `genesis=decaf`.
3. Run the workflow with the approved application image pinned by digest.

Replace the placeholders below with the deployment's values:

```bash
gh workflow run cas.yml --ref main \
  -f chain=CHAIN \
  -f genesis=mainnet \
  -f cas_image_path=APP_IMAGE_TAG_AT_DIGEST \
  -f aws_region=REGION \
  -f aws_secret_id=cas/CHAIN/config \
  -f enforce_config=true
```

The queue limit (`streamer.max_full_queue_entries`), trusted feed signer, verifier,
and genesis are measured inputs. Changing them requires rebuilding the enclave
and authorizing the new hash. Runtime endpoints, heights, and the operator key
are supplied through Secrets Manager.

## Deploy

Use the workflow's published release as the source of truth:

- `measurements.json`: runner digest, PCR0, enclave hash, and build provenance.
- `committed-config.json`: the exact config with the selected genesis included.

Have the verifier's owner Safe authorize the enclave hash, then update the
runner pin in the deployment repository and review its Terraform plan. Take the
exact `runner-image-pinned` reference from the release rather than constructing a
tag. Each CAS build attempt publishes a new release identity.
