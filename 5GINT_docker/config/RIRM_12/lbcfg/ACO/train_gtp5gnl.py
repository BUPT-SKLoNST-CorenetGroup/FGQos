import time

import Environment

BW = ["1M", "1M", "1M", "1M", "1M", "1M", "1M", "1M", "1M", "1M"]

if __name__ == "__main__":
    env = Environment.Gtp5gNLEnv()
    state = env.reset()
    for i in range(0, 10):
        env.step(BW[i])
        time.sleep(10)
    time.sleep(100)
    env.reset()
