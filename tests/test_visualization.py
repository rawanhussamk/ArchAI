from shapely.geometry import box

from backend.services import visualization


class RateLimitedResponse:
    status_code = 429
    ok = False


def test_cloudflare_rate_limit_is_reported_without_failing_layout(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "test-account")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test-token")
    monkeypatch.setattr(
        visualization.requests,
        "post",
        lambda *args, **kwargs: RateLimitedResponse(),
    )

    result = visualization.generate_visualization(
        design_brief={},
        layout_result={"selected_placements": []},
        room_polygon=box(0, 0, 4, 4),
        output_path=tmp_path / "visualization.png",
    )

    assert result["status"] == "unavailable"
    assert "quota or rate limit" in result["reason"]
