import asyncio, time
print("== Names: UnboundLocalError ==")
count = 0
def bump():
    try:
        count += 1
    except UnboundLocalError as e:
        print("UnboundLocalError:", e)
bump()
print("== Names: late-binding closures ==")
handlers = [lambda: i for i in range(3)]
print([h() for h in handlers])
handlers = [lambda i=i: i for i in range(3)]
print([h() for h in handlers])
print("== Expressions ==")
print("-2 ** 2 =", -2 ** 2, "| (-2) ** 2 =", (-2) ** 2)
print("0.1 + 0.2 == 0.3 ->", 0.1 + 0.2 == 0.3, "| value:", 0.1 + 0.2)
print("7 / 2 =", 7 / 2, "| 7 // 2 =", 7 // 2, "| -7 // 2 =", -7 // 2)
try:
    "Score: " + 5
except TypeError as e:
    print("TypeError:", e)
print("3 > 2 > 1 ->", 3 > 2 > 1, "| (3 > 2) > 1 ->", (3 > 2) > 1)
print("== Control ==")
tags = ["python", "", "", "fastapi"]
for t in tags:
    if t == "":
        tags.remove(t)
print("after removing blanks while looping:", tags)
def risky():
    try:
        return int("abc")
    except:
        return 0
print("bare except hides the bug ->", risky())
print("== Subprograms ==")
def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
print(add_tag("a"), add_tag("b"))
def modify(lst, n):
    lst.append(99); n += 1; lst = [0]
nums, k = [1, 2], 10
modify(nums, k)
print("after modify(nums, k):", nums, k)
async def job():
    await asyncio.sleep(0.1); return "done"
async def forgot_await():
    r = job()
    print("without await:", type(r).__name__); r.close()
    print("with await:", await job())
asyncio.run(forgot_await())
async def blocking():
    t = time.perf_counter()
    await asyncio.gather(*(asyncio.to_thread(time.sleep, 0.3) for _ in range(3)))
    a = time.perf_counter() - t
    t = time.perf_counter()
    async def bad(): time.sleep(0.3)
    await asyncio.gather(*(bad() for _ in range(3)))
    print(f"to_thread {a:.2f}s vs blocking sleep in async def {time.perf_counter()-t:.2f}s")
asyncio.run(blocking())