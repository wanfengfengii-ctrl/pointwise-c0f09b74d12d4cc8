from canvas.grid import Grid


def count_changed_cells(previous: Grid, current: Grid) -> int:
    return sum(before != after for before, after in zip(previous, current, strict=True))


def adjacent_change_counts(grids: tuple[Grid, ...]) -> tuple[int | None, ...]:
    if not grids:
        return ()
    return (None,) + tuple(count_changed_cells(before, after) for before, after in zip(grids, grids[1:]))
