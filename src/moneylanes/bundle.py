import html
import json
from pathlib import Path
from typing import Any

from moneylanes.flows import load_flows
from moneylanes.layout import build_view_model

VIZ_DIR = Path(__file__).resolve().parent / "viz"
DATA_PLACEHOLDER = "<!-- MONEYLANES_DATA -->"
SCRIPT_PLACEHOLDER = "<!-- MONEYLANES_SCRIPT -->"
TITLE_PLACEHOLDER = "<!-- MONEYLANES_TITLE -->"


def serialize_view_model(view: dict[str, Any]) -> str:
    return json.dumps(view, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def render_standalone_html(view: dict[str, Any]) -> str:
    template = (VIZ_DIR / "index.html").read_text(encoding="utf-8")
    renderer_js = (VIZ_DIR / "renderer.js").read_text(encoding="utf-8")
    locale = str(view.get("locale") or "en")
    title = html.escape(str(view.get("title") or "money-lanes"))
    data_tag = f"<script>window.MONEYLANES_VIEW = {serialize_view_model(view)};</script>"
    script_tag = f"<script>\n{renderer_js.replace('</script', '<\\/script')}\n</script>"
    return (
        template.replace('lang="en"', f'lang="{html.escape(locale)}"', 1)
        .replace(TITLE_PLACEHOLDER, title, 1)
        .replace(DATA_PLACEHOLDER, data_tag, 1)
        .replace(SCRIPT_PLACEHOLDER, script_tag, 1)
    )


def build_html_file(flows_path: Path, output_path: Path) -> Path:
    doc = load_flows(flows_path)
    view = build_view_model(doc)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_standalone_html(view), encoding="utf-8")
    return out
