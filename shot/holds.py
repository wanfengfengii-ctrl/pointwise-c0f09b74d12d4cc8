from shot.exposures import create_exposures
from storage import Problem


def insert_held_exposures(db, shot_id, exposures, frame_id, at, count):
    if type(at) is not int or not 1 <= at <= len(exposures) + 1:
        raise Problem(422, '起插位置不在当前拍序范围中')
    if type(count) is not int or count < 1:
        raise Problem(422, '持帧数须为含首拍的正整数')
    inserted = create_exposures(db, shot_id, frame_id, count)
    position = at - 1
    return exposures[:position] + inserted + exposures[position:]
