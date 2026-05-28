from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DeploymentPaths:
    deployment_root: Path
    model_root: Path
    rkllm_source: Path
    rknn_source: Path


def missing_default_message(target: str) -> str:
    return (
        "Default artifact discovery only works when this bundle still sits inside the full "
        f"rk3588 workspace. Pass --{target} explicitly if you already copied glimpse-rk3588 "
        "out as a standalone deployment folder."
    )


def newest_match(directory: Path, pattern: str) -> Path | None:
    matches = sorted(
        directory.glob(pattern),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    return matches[0] if matches else None


def resolve_default_rkllm(repo_root: Path) -> Path:
    rkllm_dir = repo_root / "rknn-llm" / "examples" / "multimodal_model_demo" / "rkllm"
    if not rkllm_dir.is_dir():
        raise SystemExit(missing_default_message("rkllm"))
    latest = newest_match(rkllm_dir, "*.rkllm")
    if latest is None:
        raise SystemExit(
            "No .rkllm artifact was found under "
            f"{rkllm_dir}. Finish the RKLLM export or pass --rkllm explicitly."
        )
    return latest


def resolve_default_rknn(repo_root: Path) -> Path:
    default_rknn = (
        repo_root
        / "rknn-llm"
        / "examples"
        / "multimodal_model_demo"
        / "rknn"
        / "glimpse-v1_vision_rk3588.rknn"
    )
    if not default_rknn.is_file():
        raise SystemExit(
            f"Missing required source file: {default_rknn}. {missing_default_message('rknn')}"
        )
    return default_rknn


def parse_args() -> argparse.Namespace:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent
    default_model_root = script_dir / "models" / "glimpse-v1"

    parser = argparse.ArgumentParser(
        description="Stage Glimpse RKLLM and RKNN artifacts into the rkllama model layout.",
    )
    parser.add_argument(
        "--rkllm",
        type=Path,
        default=None,
        help="Path to the exported .rkllm file. Defaults to the newest file under the multimodal export folder.",
    )
    parser.add_argument(
        "--rknn",
        type=Path,
        default=None,
        help="Path to the exported vision .rknn file.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_model_root,
        help="Model directory to populate for rkllama.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite staged model files if they already exist.",
    )
    return parser.parse_args()


def validate_source(path: Path, suffix: str) -> Path:
    resolved = path.resolve()
    if not resolved.exists():
        raise SystemExit(f"Missing required source file: {resolved}")
    if resolved.suffix.lower() != suffix:
        raise SystemExit(f"Expected a {suffix} file, got: {resolved}")
    return resolved


def stage_file(source: Path, destination: Path, overwrite: bool) -> None:
    if destination.exists() and not overwrite:
        raise SystemExit(
            f"Destination already exists: {destination}. Re-run with --force to overwrite it."
        )
    shutil.copy2(source, destination)


def build_paths(args: argparse.Namespace) -> DeploymentPaths:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent
    rkllm_source = validate_source(args.rkllm or resolve_default_rkllm(repo_root), ".rkllm")
    rknn_source = validate_source(args.rknn or resolve_default_rknn(repo_root), ".rknn")

    return DeploymentPaths(
        deployment_root=script_dir,
        model_root=args.output_dir.resolve(),
        rkllm_source=rkllm_source,
        rknn_source=rknn_source,
    )


def main() -> None:
    args = parse_args()
    paths = build_paths(args)

    paths.model_root.mkdir(parents=True, exist_ok=True)

    rkllm_destination = paths.model_root / "model.rkllm"
    rknn_destination = paths.model_root / "vision.rknn"

    stage_file(paths.rkllm_source, rkllm_destination, overwrite=args.force)
    stage_file(paths.rknn_source, rknn_destination, overwrite=args.force)

    print(f"Staged RKLLM: {paths.rkllm_source} -> {rkllm_destination}")
    print(f"Staged RKNN:  {paths.rknn_source} -> {rknn_destination}")
    print("Next step: copy .env.example to .env, then run 'docker compose up -d' on the RK3588 board.")


if __name__ == "__main__":
    main()
