import configtyperExp

class Server(configtyperExp.Config):
    debug: bool
    max_players: int
    timeout: float

class World(configtyperExp.Config):
    gravity: float
    spawn_points: list[int]
    difficulty: str

class User(configtyperExp.Config):
    admin_name: str

class GameConfig(configtyperExp.Config):
    server: Server
    world: World
    user: User

def test_config(file_path):
    cfg = GameConfig.load(file_path)
    print(f"Loaded from: {file_path}")
    print(cfg.server.debug)
    print(cfg.world.spawn_points)
    print(cfg.user.admin_name)
    print("---")


if __name__ == "__main__":
    test_config("test_config.ini")  # should print values from .ini