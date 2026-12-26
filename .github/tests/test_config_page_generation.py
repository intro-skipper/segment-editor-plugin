import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
CONFIG_PAGE = Path("SegmentEditorPlugin/Configuration/configPage.html")


def generator(workflow):
    content = (REPO / f".github/workflows/{workflow}.yml").read_text()
    step = content.split("- name: Update configPage.html with build output links\n", 1)[1]
    block = step.split("        run: |\n", 1)[1].split("\n      - name:", 1)[0]
    return "\n".join(line.removeprefix("          ") for line in block.splitlines()).strip()


class ConfigPageGenerationTests(unittest.TestCase):
    def generate(self, workflow, mount):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / CONFIG_PAGE
            target.parent.mkdir(parents=True)
            target.write_text((REPO / CONFIG_PAGE).read_text())
            dist = root / "SegmentEditorPlugin/dist/index.html"
            dist.parent.mkdir(parents=True)
            dist.write_text(
                '<html><head>\n'
                '<script type="module" crossorigin src="../SegmentEditor/assets/index-new.js"></script>\n'
                '<link rel="stylesheet" href="../SegmentEditor/assets/index-new.css">\n'
                '<link rel="icon" href="../SegmentEditor/favicon.png">\n'
                f'</head><body>{mount}</body></html>'
            )
            result = subprocess.run(
                [sys.executable, "-c", generator(workflow)],
                cwd=root,
                capture_output=True,
                text=True,
            )
            return result, target.read_text()

    def assert_generated(self, mount):
        for workflow in ("build", "release"):
            with self.subTest(workflow=workflow):
                result, html = self.generate(workflow, mount)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('<div id="segment-editor-root"></div>', html)
                self.assertIn('../SegmentEditor/assets/index-new.js', html)
                self.assertIn('../SegmentEditor/assets/index-new.css', html)
                self.assertNotIn('rel="icon"', html)
                self.assertNotIn('Loading placeholder', html)

    def test_empty_mount(self):
        self.assert_generated('<div id="segment-editor-root"></div>')

    def test_mount_with_nested_loading_placeholder(self):
        self.assert_generated(
            '<div id="segment-editor-root">'
            '<div id="loading"><span>Loading placeholder</span></div>'
            '<div></div></div>'
        )

    def test_mount_with_attributes_and_whitespace(self):
        self.assert_generated(
            "<div\nclass='app'\nid='segment-editor-root'\n>"
            "<div aria-hidden='true'>Loading placeholder</div></div>"
        )

    def test_mount_inside_id_bearing_wrapper(self):
        self.assert_generated(
            '<div id="layout"><div id="segment-editor-root"></div></div>'
        )

    def test_populated_mount_after_id_bearing_sibling(self):
        self.assert_generated(
            '<div id="header">Header</div>'
            '<div id="segment-editor-root"><span>Loading placeholder</span></div>'
        )

    def test_unrelated_div_is_not_a_mount(self):
        for workflow in ("build", "release"):
            with self.subTest(workflow=workflow):
                result, html = self.generate(workflow, '<div id="layout"></div>')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Could not find the frontend mount element", result.stderr)
                self.assertEqual(html, (REPO / CONFIG_PAGE).read_text())

    def test_missing_mount_is_rejected(self):
        for workflow in ("build", "release"):
            with self.subTest(workflow=workflow):
                result, html = self.generate(workflow, "<p>No mount</p>")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Could not find the frontend mount element", result.stderr)
                self.assertEqual(html, (REPO / CONFIG_PAGE).read_text())

    def test_workflows_use_the_same_generator(self):
        self.assertEqual(generator("build"), generator("release"))


if __name__ == "__main__":
    unittest.main()
