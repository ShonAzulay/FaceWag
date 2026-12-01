"""Generate placeholder stimuli until the real frames and model outputs arrive.

Creates 8 schematic "dog face" SVGs (4 dogs x 2 states) balanced over the four
state x model-outcome cells, plus stimuli/stimuli.json with AOI polygons and
made-up model attention. Every value here is fake and flagged
``placeholder: true``; replace the whole folder for a real study.

    python scripts/make_placeholder_stimuli.py
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "stimuli"
W, H = 800, 800

# Normalized AOI rectangles (x0, y0, x1, y1) matching the drawing below.
AOIS = {
    "ears": [(0.08, 0.10, 0.30, 0.55), (0.70, 0.10, 0.92, 0.55)],
    "forehead": [(0.32, 0.16, 0.68, 0.36)],
    "eyes": [(0.30, 0.37, 0.70, 0.50)],
    "nose_mouth": [(0.33, 0.55, 0.67, 0.86)],
}

COLORS = ["#c8a165", "#8a5a2b", "#e3c99a", "#3b2a1e"]

# (dog, state, model_prediction)
PLAN = [
    ("dogA", "positive", "positive"),
    ("dogA", "negative", "negative"),
    ("dogB", "positive", "negative"),
    ("dogB", "negative", "positive"),
    ("dogC", "positive", "positive"),
    ("dogC", "negative", "positive"),
    ("dogD", "positive", "negative"),
    ("dogD", "negative", "negative"),
]


def rect_poly(r):
    x0, y0, x1, y1 = r
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def svg(color: str, label: str, ears_back: bool) -> str:
    ear_rot = 18 if ears_back else -6
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<rect width="100%" height="100%" fill="#e9ecef"/>
<g fill="{color}" stroke="#222" stroke-width="4">
  <ellipse cx="{0.19*W}" cy="{0.33*H}" rx="{0.09*W}" ry="{0.21*H}" transform="rotate({ear_rot} {0.19*W} {0.15*H})"/>
  <ellipse cx="{0.81*W}" cy="{0.33*H}" rx="{0.09*W}" ry="{0.21*H}" transform="rotate({-ear_rot} {0.81*W} {0.15*H})"/>
  <ellipse cx="{0.5*W}" cy="{0.48*H}" rx="{0.24*W}" ry="{0.34*H}"/>
</g>
<ellipse cx="{0.5*W}" cy="{0.70*H}" rx="{0.13*W}" ry="{0.13*H}" fill="#f1e3c8" stroke="#222" stroke-width="3"/>
<circle cx="{0.40*W}" cy="{0.435*H}" r="{0.03*W}" fill="#1b1b1b"/>
<circle cx="{0.60*W}" cy="{0.435*H}" r="{0.03*W}" fill="#1b1b1b"/>
<ellipse cx="{0.5*W}" cy="{0.62*H}" rx="{0.05*W}" ry="{0.035*H}" fill="#1b1b1b"/>
<path d="M {0.43*W} {0.76*H} Q {0.5*W} {0.80*H} {0.57*W} {0.76*H}" fill="none" stroke="#222" stroke-width="4"/>
<text x="50%" y="{0.96*H}" text-anchor="middle" font-family="Arial" font-size="28" fill="#555">PLACEHOLDER {label}</text>
</svg>"""


def main() -> None:
    (OUT / "images").mkdir(parents=True, exist_ok=True)
    dogs = sorted({d for d, _, _ in PLAN})
    stimuli = []
    for i, (dog, state, pred) in enumerate(PLAN, start=1):
        sid = f"ph{i:02d}"
        (OUT / "images" / f"{sid}.svg").write_text(
            svg(COLORS[dogs.index(dog)], sid, ears_back=(state == "negative")), encoding="utf-8"
        )
        stimuli.append({
            "id": sid,
            "file": f"images/{sid}.svg",
            "dog_id": dog,
            "true_state": state,
            "model_prediction": pred,
            "model_confidence": 0.75,
            "model_unseen_dog": None,
            "source": "placeholder",
            "aoi_polygons": {k: [rect_poly(r) for r in v] for k, v in AOIS.items()},
            "model_aoi_attention": {"eyes": 0.40, "ears": 0.25, "forehead": 0.10, "nose_mouth": 0.25},
        })
    manifest = {"version": "placeholder-1", "placeholder": True, "stimuli": stimuli}
    (OUT / "stimuli.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {len(stimuli)} placeholder stimuli to stimuli/")


if __name__ == "__main__":
    main()
