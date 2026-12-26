"""Check MOSS-First launch profiles against a captured registry and saved workflow closure."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
UNIFIED = "ComfyUI-Unified-Prompt-Workbench"
LORA_MANAGER = "comfyui-lora-manager"
EXPECTED_PROFILES = ("production", "moss-minimal", "diagnostic", "maintenance")
FRONTEND_TYPES = {
    "MarkdownNote",
    "Note",
    "Reroute",
    "PrimitiveNode",
    "Fast Groups Muter (rgthree)",
    "Fast Groups Bypasser (rgthree)",
    "Label (rgthree)",
}


def selected_workflows(profile: str, workflows: list[dict]):
    for workflow in workflows:
        name = Path(workflow["path"]).name
        selected = False
        if profile in {"production", "diagnostic"}:
            selected = name.startswith("MOSS_")
        elif profile == "moss-minimal":
            selected = name in {"MOSS_精简生产_v1.json", "MOSS_指令编辑_v1.json"}
        if selected:
            yield workflow


def validate(inventory: dict, profiles: dict[str, list[str]]) -> dict:
    merged = {item["directory"] for item in inventory.get("module_manifest", {}).get("modules", [])}
    results = {}
    errors = []
    for profile, names in profiles.items():
        failures = []
        missing_paths = [name for name in names if not (ROOT / "ComfyUI/custom_nodes" / name).is_dir()]
        if missing_paths:
            failures.append({"missing_plugin_directories": missing_paths})
        if len(names) != len(set(names)):
            failures.append({"duplicate_profile_entries": True})
        if set(names) & merged:
            failures.append({"empty_compatibility_entries": sorted(set(names) & merged)})
        if UNIFIED in names and LORA_MANAGER in names:
            failures.append({"workbench_lora_manager_conflict": True})
        if profile in {"production", "moss-minimal", "diagnostic"} and LORA_MANAGER not in names:
            failures.append({"lora_manager_missing": True})
        if profile in {"production", "moss-minimal", "diagnostic"} and UNIFIED in names:
            failures.append({"unified_workbench_forbidden": True})
        covered = []
        for workflow in selected_workflows(profile, inventory["workflows"]):
            owners = {
                module.split(".", 1)[1].split(".", 1)[0]
                for module in workflow["modules"]
                if module.startswith("custom_nodes.")
            }
            if any(kind.endswith("(rgthree)") for kind in workflow["types"]):
                owners.add("rgthree-comfy")
            missing = sorted(owners - set(names))
            unknown = sorted(set(workflow["unregistered"]) - FRONTEND_TYPES)
            if missing or unknown:
                failures.append({
                    "workflow": workflow["path"],
                    "missing_plugins": missing,
                    "unregistered_backend_types": unknown,
                })
            covered.append({
                "workflow": workflow["path"],
                "required_plugins": sorted(owners),
                "missing_plugins": missing,
                "unregistered_backend_types": unknown,
            })
        process = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(ROOT / "production_tools/launch.py"), profile, "--dry-run"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
        )
        if process.returncode != 0:
            failures.append({"dry_run_failed": True})
        else:
            launch = json.loads(process.stdout)
            if "--disable-all-custom-nodes" not in launch["args"] or "--whitelist-custom-nodes" not in launch["args"]:
                failures.append({"whitelist_flags_missing": True})
            if any(name not in launch["args"] for name in names):
                failures.append({"dry_run_profile_entries_missing": True})
        results[profile] = {
            "plugins": len(names),
            "workflows": covered,
            "failures": failures,
            "dry_run_passed": process.returncode == 0,
        }
        errors.extend({"profile": profile, **failure} for failure in failures)
    return {
        "checked_at": datetime.now().astimezone().isoformat(),
        "passed": not errors,
        "profiles": results,
        "failures": errors,
        "registry_captured_at": inventory["checked_at"],
        "limits": (
            "Offline dependency/launch-command validation using the captured live registry, including nested subgraphs. "
            "No server or model was started; profile-specific plugin import/runtime acceptance remains separate."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--profiles", type=Path, default=ROOT / "production_tools/profiles.json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = validate(
        json.loads(args.inventory.read_text(encoding="utf-8")),
        json.loads(args.profiles.read_text(encoding="utf-8")),
    )
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(
        {
            "passed": result["passed"],
            "profiles": {
                key: {"plugins": value["plugins"], "workflows": len(value["workflows"]), "failures": len(value["failures"])}
                for key, value in result["profiles"].items()
            },
        },
        ensure_ascii=False,
    ))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
