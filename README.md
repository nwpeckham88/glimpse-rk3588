# Glimpse RK3588 Deployment

This folder is a board-side deployment bundle for running the exported Glimpse multimodal model with `rkllama` on an RK3588 device.

It uses the upstream `rkllama` container image instead of a custom local image because the published image already targets the runtime versions that match this conversion flow:

- `rkllm-runtime` 1.2.3
- `rknn-runtime` 2.3.2

## What This Folder Expects

- A generated `.rkllm` language model export.
- A generated `.rknn` vision encoder export.
- Docker running on the RK3588 board itself.

Run the staging step on the machine that holds the exported model artifacts. Run the container itself on the RK3588 board's Linux Docker engine, not on Windows Docker Desktop.

## Files

- `compose.yaml`: runs the official `rkllama` container.
- `models/glimpse-v1/Modelfile`: seeds the Glimpse-specific multimodal settings.
- `prepare_model_layout.py`: stages the generated `.rkllm` and `.rknn` files into `models/glimpse-v1/`.
- `.env.example`: optional container settings.

## Glimpse Runtime Settings

The `Modelfile` is pre-seeded with the Glimpse/Gemma3 multimodal properties used during export:

- `IMAGE_WIDTH=896`
- `IMAGE_HEIGHT=896`
- `N_IMAGE_TOKENS=256`
- `IMG_START=<start_of_image>`
- `IMG_END=<end_of_image>`
- `IMG_CONTENT=<image_soft_token>`

These values come from the local Rockchip multimodal demo notes for `llmvision/glimpse-v1`.

Per the upstream `rkllama` README, multimodal encoder `.rknn` files are auto-discovered when they sit in the same model directory as the `.rkllm` and `Modelfile`. That is why this bundle stages the vision encoder as `models/glimpse-v1/vision.rknn` instead of adding a separate vision-path field to the `Modelfile`.

## 1. Stage The Models

Run this on the machine that still has the full `rk3588/` workspace and the exported artifacts:

```powershell
cd D:\Development\rk3588\glimpse-rk3588
python .\prepare_model_layout.py
```

If the RKLLM file is not the newest one in the export folder, or if this bundle has already been copied out of the full workspace, pass both artifacts explicitly:

```powershell
python .\prepare_model_layout.py --rkllm D:\path\to\your\model.rkllm --rknn D:\path\to\your\vision.rknn --force
```

After staging, `models/glimpse-v1/` should contain:

```text
models/
  glimpse-v1/
    Modelfile
    model.rkllm
    vision.rknn
```

## 2. Copy The Bundle To The Board

Copy the entire `glimpse-rk3588/` folder to the RK3588 board.

## 3. Configure And Start The Container

On the board:

```bash
cd ~/glimpse-rk3588
cp .env.example .env
docker compose pull
docker compose up -d
```

Copying `.env.example` to `.env` is optional if you are happy with the defaults. It is only needed when you want to change the image tag, container name, port, or debug flag.

If you are upgrading from an earlier copy of this bundle, note that the default port is now `8133` instead of `8080`. To keep using the old port, create `.env` and set `RKLLAMA_PORT=8080` before starting the container.

The container runs `rkllama` with:

- privileged access enabled
- `/opt/rkllama/models` mounted from `./models`
- persistent `data`, `logs`, and Hugging Face cache directories
- port `8133` exposed by default
- a health check against `/api/tags`

## 4. Smoke Test

List loaded models:

```bash
curl http://localhost:8133/api/tags
```

Or use the bundled client inside the running container:

```bash
docker compose exec rkllama rkllama_client list
```

Check the container health state too:

```bash
docker compose ps
```

## Notes

- `HUGGINGFACE_PATH="llmvision/glimpse-v1"` is included so `rkllama` can fetch tokenizer and template assets on first run. The board needs outbound network access the first time this model is initialized.
- For air-gapped deployment, warm the model once on a connected board and keep the downloaded tokenizer files under `models/glimpse-v1/` when you move the bundle offline.
- If port `8133` is already in use on the board, create `.env` and set `RKLLAMA_PORT` to another available port before running `docker compose up -d`.
- If bridged networking causes issues on your board image, switch to host networking in `compose.yaml` and remove the `ports` section.
- Docker may create `data/`, `logs/`, and `cache/` as root-owned directories on the host. If that makes log inspection annoying, fix ownership after first run with `sudo chown -R $USER:$USER data logs cache`.
- `TEMPERATURE=0.2` in the `Modelfile` is only a conservative default for VLM question-answering. Tune it to your workload.
- The official `rkllama` README documents multimodal support for Qwen2VL, Qwen2.5VL, Qwen3VL, MiniCPMV4, MiniCPMV4.5, and InternVL3.5. Glimpse is not explicitly listed upstream, so treat this bundle as the correct wiring for the exported files, with final runtime compatibility to be validated on-device.