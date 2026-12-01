from release.archive import save_review_copy
from review.previews import read_preview, read_preview_timeline
from review.resolve import resolve_working_sources
from shot.sheets import read_sheet
from shot.shots import read_shot
from storage import Problem, require_record_number, transaction


def approve_preview(db, shot_id, preview_id):
    require_record_number(preview_id, '预览号')
    with transaction(db, write=True):
        shot = read_shot(db, shot_id)
        preview = read_preview(db, shot.id, preview_id)
        if shot.sheet_id != preview.sheet_id:
            raise Problem(409, '所审工作谱已变，请重新预览')
        sheet = read_sheet(db, shot.id, shot.sheet_id)
        if resolve_working_sources(db, sheet) != preview.revisions:
            raise Problem(409, '所审源画已有新修订，请重新预览')
        if not sheet.exposures:
            raise Problem(422, '无可审拍位，不能签出')
        beats = read_preview_timeline(db, preview)
        return save_review_copy(db, shot, preview, beats)
