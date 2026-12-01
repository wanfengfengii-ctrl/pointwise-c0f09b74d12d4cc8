from dataclasses import dataclass

from canvas.grid import Grid
from review.differences import adjacent_change_counts
from review.resolve import ResolvedSource
from shot.sheets import ShotSheet


@dataclass(frozen=True)
class ReviewBeat:
    number: int
    exposure_id: int
    frame_id: str
    revision_id: int
    grid: Grid
    changed: int | None


def build_timeline(sheet: ShotSheet, sources: dict[str, ResolvedSource]):
    ordered_sources = [sources[exposure.frame_id] for exposure in sheet.exposures]
    changed = adjacent_change_counts(tuple(source.grid for source in ordered_sources))
    return tuple(
        ReviewBeat(number, exposure.id, source.frame_id, source.revision_id, source.grid, count)
        for number, (exposure, source, count) in enumerate(
            zip(sheet.exposures, ordered_sources, changed, strict=True), 1,
        )
    )
