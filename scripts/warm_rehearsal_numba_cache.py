"""Warm the existing Numba disk cache with one real Moon observation at image build time."""

from terrawindow_geo.rehearsal_service import RehearsalRequest, evaluate


request = RehearsalRequest.model_validate(
    {
        "candidate": {"dataset": {"id": "lola-5mpp-site01"}, "scales_m": [40]},
        "start_utc": "2026-12-14T00:00:00Z",
        "end_utc": "2026-12-14T02:00:00Z",
        "step_minutes": 120,
        "scale_m": 40,
    }
)
result = evaluate(request)
assert len(result["observations"]) == 1, "Numba warmup did not evaluate one real observation"
print("TERRAWINDOW Numba cache warmed from the packaged LOLA dataset")
