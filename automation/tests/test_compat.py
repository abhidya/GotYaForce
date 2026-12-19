"""Guard the command and graph inventory through repository reorganization."""

import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from automation.graphs.batch import plan_batch
from automation.quality.workflow_reference import reference

ROOT = Path(__file__).resolve().parents[2]

# Existing commands are a compatibility contract. Additional names are fine.
LEGACY_COMMANDS = frozenset(
    """
    atlas:build atlas:curate atlas:dev atlas:preview audit:family-state-machines
    audit:move-unblockers audit:move-wiring audit:stage-readability build check clean
    convert convert:glb dev docs:check docs:generate export:borg-anim extract format
    gen:command-move-tables import:oghidra-port index:decomp inventory:archive-load
    inventory:challenge-flow inventory:challenge-memory lint lint:fix lint:policy
    lint:staged manifest manifest:model-library manifest:stage-catalog
    manifest:stage-render-state manifest:stages manifest:ui-scenes port:finish:poc
    port:finish:poc:fresh port:finish:poc:resume runtime:assets selfcheck:1p
    selfcheck:arrow-projectiles selfcheck:battle-input-focus
    selfcheck:battle-pause-edge selfcheck:battle-scene-morph
    selfcheck:beam-projectiles selfcheck:browser-cdp selfcheck:browser-poc-gate
    selfcheck:camera selfcheck:challenge-flow selfcheck:challenge-stages
    selfcheck:double-clone-mirror selfcheck:first-stage-wall selfcheck:force-builder
    selfcheck:force-model-lookup selfcheck:game-session selfcheck:gatling-projectiles
    selfcheck:gblack-charge selfcheck:gblack-wave selfcheck:get-settlement
    selfcheck:gred-ranged selfcheck:hud selfcheck:menu-flow
    selfcheck:ninja-projectiles selfcheck:powered-launch-flashes
    selfcheck:readability-flagged-stages selfcheck:revolver-launch-flashes
    selfcheck:rom selfcheck:source-animation selfcheck:source-terrain-grid
    selfcheck:switching-field selfcheck:teleport selfcheck:time-bomber-projectiles
    selfcheck:title-frontend selfcheck:xammo smoke:browser smoke:rom-runtime swarm
    sync:assets test:camera-exports test:collision-grid test:oghidra-port test:oracle
    test:quality test:render-disposal test:render-loop test:repo-policy test:swarm
    typecheck typecheck:swarm verify:contributor verify:docs verify:oghidra-port
    """.split()
)


class CompatibilityTests(unittest.TestCase):
    def test_batch_entrypoints(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = str(Path(folder) / "missing.c")
            for entry in (["scripts/deobfuscate.py"], ["-m", "scripts.deobfuscate"]):
                with self.subTest(entry=entry):
                    result = subprocess.run(
                        [sys.executable, *entry, "--batch", missing],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("No matching inputs", result.stderr)

    def test_batch_rejects_hardlinked_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = (Path(folder) / name for name in ("one.c", "two.c"))
            first.touch()
            second.touch()
            output = first.with_suffix(".clean.c")
            output.hardlink_to(second)
            with self.assertRaisesRegex(ValueError, "aliases"):
                plan_batch([first, second])
            output.unlink()
            output.touch()
            second.with_suffix(".clean.c").hardlink_to(output)
            with self.assertRaisesRegex(ValueError, "aliases"):
                plan_batch([first, second])

    def test_command_inventory_and_sources(self):
        scripts = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))[
            "scripts"
        ]
        self.assertSetEqual(LEGACY_COMMANDS.difference(scripts), set())
        for name, command in scripts.items():
            with self.subTest(command=name):
                self.assertTrue(command.strip())
                tokens = shlex.split(command)
                for index, token in enumerate(tokens):
                    if token == "pnpm" and not tokens[index + 1].startswith("-"):
                        self.assertIn(tokens[index + 1], scripts)
                    if (
                        index
                        and tokens[index - 1] == "-m"
                        and token.startswith("automation")
                    ):
                        module = ROOT.joinpath(*token.split("."))
                        entry = (
                            module / "__main__.py"
                            if module.is_dir()
                            else module.with_suffix(".py")
                        )
                        self.assertTrue(entry.is_file(), token)
                    if index and tokens[index - 1] == "-s" and "discover" in tokens:
                        self.assertTrue((ROOT / token).is_dir(), token)
                    if not token.endswith(
                        (".py", ".mjs", ".js", ".cjs", ".ts", ".json", ".toml")
                    ):
                        continue
                    # This self-check builds its emitted JavaScript first.
                    if (
                        token
                        == "packages/missions/dist/gotchaBoxSettlement.selfcheck.js"
                    ):
                        self.assertIn(
                            "pnpm --filter @gf/missions build &&",
                            command.partition(token)[0],
                        )
                        token = "packages/missions/src/gotchaBoxSettlement.selfcheck.ts"
                    self.assertTrue((ROOT / token).is_file(), token)

    def test_reference_preserves_live_graphs_and_cli(self):
        actual = reference()
        for graph, node in {
            "maintenance": "approval",
            "contribution": "open_draft",
            "audit": "scan",
            "batch": "process",
            "doc_review": "advise",
        }.items():
            self.assertIn(node, {edge[1] for edge in actual["graphs"][graph]})
        commands = {line.split()[0] for line in actual["cli"]}
        self.assertTrue(
            set(
                "audit links doctor review-docs task status resume approve reject".split()
            )
            <= commands
        )
        self.assertIn("LLM_MODEL", actual["config"]["automation/providers/local.py"])
