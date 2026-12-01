from dataclasses import dataclass

from art.frames import read_frame
from art.revisions import read_revision_grid
from canvas.grid import Grid


@dataclass(frozen=True)
class ResolvedSource:
    frame_id: str
    revision_id: int
    grid: Grid


def resolve_working_sources(db, sheet):
    frame_ids = dict.fromkeys(exposure.frame_id for exposure in sheet.exposures)
    return {frame_id: read_frame(db, frame_id).head_id for frame_id in frame_ids}


def read_fixed_sources(db, revisions):
    sources = {}
    for frame_id, revision_id in revisions.items():
        grid = read_revision_grid(db, frame_id, revision_id)
        sources[frame_id] = ResolvedSource(frame_id, revision_id, grid)
    return sources
