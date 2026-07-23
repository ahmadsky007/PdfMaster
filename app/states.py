from aiogram.fsm.state import State, StatesGroup


class Flow(StatesGroup):
    """States where the bot is waiting for typed input for a chosen op.

    The pending target PDF path is stored in FSM data under ``pdf``.
    """

    split = State()
    extract = State()
    delete = State()
    watermark = State()
    protect = State()
    unlock = State()
