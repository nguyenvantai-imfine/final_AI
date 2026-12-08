class Entity:
    __slots__ = ("row", "col", "hp")

    def __init__(self, row: int, col: int, hp: int):
        self.row = row
        self.col = col
        self.hp = hp

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def take_damage(self, amount: int = 1) -> None:
        self.hp = max(0, self.hp - amount)


class Tank(Entity):
    __slots__ = ("player_id", "direction")

    def __init__(self, player_id: int, row: int, col: int, direction: tuple, hp: int = 6):
        super().__init__(row, col, hp)
        self.player_id = player_id
        self.direction = direction  # (dr, dc)

    def clone(self) -> "Tank":
        return Tank(self.player_id, self.row, self.col, self.direction, self.hp)


class Base(Entity):
    __slots__ = ("player_id",)

    def __init__(self, player_id: int, row: int, col: int, hp: int = 9):
        super().__init__(row, col, hp)
        self.player_id = player_id

    def clone(self) -> "Base":
        return Base(self.player_id, self.row, self.col, self.hp)


class Wall(Entity):
    __slots__ = ()

    def __init__(self, row: int, col: int, hp: int = 3):
        super().__init__(row, col, hp)

    def clone(self) -> "Wall":
        return Wall(self.row, self.col, self.hp)


class Bullet:
    __slots__ = ("owner_id", "row", "col", "direction")

    def __init__(self, owner_id: int, row: int, col: int, direction: tuple):
        self.owner_id = owner_id
        self.row = row
        self.col = col
        self.direction = direction

    def clone(self) -> "Bullet":
        return Bullet(self.owner_id, self.row, self.col, self.direction)