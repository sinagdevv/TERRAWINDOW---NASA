"""Warm the existing Numba disk cache with one real Moon observation at image build time."""

from terrawindow_geo.rehearsal_service import RehearsalRequest, evaluate


for body, candidate, extra in (
    ("moon", {"dataset": {"id": "lola-5mpp-site01"}, "scales_m": [40]}, {"scale_m": 40}),
    (
        "earth",
        {
            "dataset": {"id": "sp-crater-copernicus-glo30"},
            "scales_m": [30],
            "bbox": {"west": -111.6801, "south": 35.5326, "east": -111.5801, "north": 35.6326, "crs": "geographic"},
        },
        {"scale_m": 30},
    ),
    (
        "mars",
        {
            "dataset": {"id": "jezero-mola-megdr128"},
            "scales_m": [926.1153344],
            "bbox": {"west": 77.45, "south": 18.35, "east": 77.55, "north": 18.45, "crs": "geographic"},
        },
        {"max_distance_m": 10_000},
    ),
):
    request = RehearsalRequest.model_validate(
        {
            "candidate": candidate,
            "start_utc": "2026-12-14T00:00:00Z",
            "end_utc": "2026-12-14T02:00:00Z",
            "step_minutes": 120,
            **extra,
        }
    )
    result = evaluate(request)
    assert result["body"] == body and len(result["observations"]) == 1, f"{body} Numba cache warmup did not evaluate one real observation"
    assert result["evidence"]["observational_validation_status"] == "NOT_VALIDATED"

print("TERRAWINDOW Numba cache warmed from packaged Earth, Moon and Mars data")
