import re
import sqlite3
from contextlib import contextmanager


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def open_db(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=5)
    db.execute('PRAGMA foreign_keys = ON')
    return db


@contextmanager
def transaction(db, *, write=False):
    nested = db.in_transaction
    if nested:
        db.execute('SAVEPOINT classroom_operation')
    else:
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
    try:
        yield
        if nested:
            db.execute('RELEASE SAVEPOINT classroom_operation')
        else:
            db.commit()
    except BaseException:
        if nested and db.in_transaction:
            db.execute('ROLLBACK TO SAVEPOINT classroom_operation')
            db.execute('RELEASE SAVEPOINT classroom_operation')
        elif db.in_transaction:
            db.rollback()
        raise


def require_code(value, label):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}', value):
        raise Problem(422, f'{label}格式无效')
    return value


def require_record_number(value, label):
    if type(value) is not int or not 0 < value < 2**63:
        raise Problem(422, f'{label}须为正整数记录号')
    return value
