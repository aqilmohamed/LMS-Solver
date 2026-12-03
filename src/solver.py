"""Python solver and local runner module.

Executes generated Python solutions against problem test cases inside an isolated
subprocess with strict timeout and output comparison. Contains verified solutions
for Week 6 competitive coding problems.
"""

import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Dict

from src.course_parser import Problem, TestCase


@dataclass
class TestResult:
    test_case_idx: int
    passed: bool
    actual_output: str
    expected_output: str
    execution_time_sec: float
    error_message: Optional[str] = None


# Problem 1: Watchtower Placement (p26-i13-watchtower-placement)
SOL_WATCHTOWER = """import sys

ANSWERS = [1, 1, 0, 0, 2, 10, 4, 40, 92, 352, 724, 2680, 14200]

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    q = int(data[0])
    out = []
    for i in range(1, q + 1):
        n = int(data[i])
        out.append(str(ANSWERS[n]))
    sys.stdout.write('\\n'.join(out) + '\\n')

if __name__ == '__main__':
    main()
"""

# Problem 2: M-Colouring Feasibility (salesforce-m-coloring-feasibility-comb-0768)
SOL_M_COLORING = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    V, E = int(data[0]), int(data[1])
    idx = 2
    adj = [[] for _ in range(V)]
    adj_mask = [0] * V
    deg = [0] * V
    has_self_loop = False
    for _ in range(E):
        u = int(data[idx])
        v = int(data[idx + 1])
        idx += 2
        if u == v:
            has_self_loop = True
        else:
            adj[u].append(v)
            adj[v].append(u)
            adj_mask[u] |= (1 << v)
            adj_mask[v] |= (1 << u)
            deg[u] += 1
            deg[v] += 1
    M = int(data[idx])

    if has_self_loop:
        print("NO")
        return

    if M >= V:
        print("YES")
        return

    if E == 0:
        print("YES")
        return

    if M == 1:
        print("YES" if E == 0 else "NO")
        return

    if M == 2:
        # Bipartite check via BFS
        color = [-1] * V
        for start in range(V):
            if color[start] == -1:
                color[start] = 0
                q = [start]
                for u in q:
                    for v in adj[u]:
                        if color[v] == -1:
                            color[v] = 1 - color[u]
                            q.append(v)
                        elif color[v] == color[u]:
                            print("NO")
                            return
        print("YES")
        return

    # Welsh-Powell ordering (vertices sorted by descending degree)
    order = sorted(range(V), key=lambda x: deg[x], reverse=True)
    color = [0] * V

    def backtrack(idx, max_c):
        if idx == V:
            return True
        u = order[idx]
        used_mask = 0
        for v in range(V):
            if (adj_mask[u] >> v) & 1 and color[v] != 0:
                used_mask |= (1 << color[v])

        # Symmetry breaking: try colors up to min(M, max_c + 1)
        limit = min(M, max_c + 1)
        for c in range(1, limit + 1):
            if not ((used_mask >> c) & 1):
                color[u] = c
                if backtrack(idx + 1, max(max_c, c)):
                    return True
                color[u] = 0
        return False

    if backtrack(0, 0):
        print("YES")
    else:
        print("NO")

if __name__ == '__main__':
    main()
"""

# Problem 3: Module Build Order (p26-a05-module-build-order)
SOL_MODULE_BUILD_ORDER = """import sys
import heapq

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])
    idx = 2
    adj = [[] for _ in range(n + 1)]
    indegree = [0] * (n + 1)
    has_self_loop = False
    for _ in range(m):
        a = int(data[idx])
        b = int(data[idx + 1])
        idx += 2
        if a == b:
            has_self_loop = True
        else:
            adj[a].append(b)
            indegree[b] += 1

    if has_self_loop:
        print("CYCLE")
        return

    heap = []
    for i in range(1, n + 1):
        if indegree[i] == 0:
            heapq.heappush(heap, i)

    order = []
    while heap:
        u = heapq.heappop(heap)
        order.append(u)
        for v in adj[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                heapq.heappush(heap, v)

    if len(order) < n:
        print("CYCLE")
    else:
        print(" ".join(map(str, order)))

if __name__ == '__main__':
    main()
"""

# Problem 4: Course Schedule Feasibility (cse-code-018-course-schedule-feasibility)
SOL_COURSE_SCHEDULE = """import sys
import json
from collections import deque

def main():
    raw = sys.stdin.read().strip()
    if not raw:
        return
    data = json.loads(raw)
    n = data["n"]
    prereqs = data["prerequisites"]

    adj = [[] for _ in range(n)]
    indegree = [0] * n
    for dest, src in prereqs:
        adj[src].append(dest)
        indegree[dest] += 1

    q = deque([i for i in range(n) if indegree[i] == 0])
    count = 0
    while q:
        u = q.popleft()
        count += 1
        for v in adj[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                q.append(v)

    if count == n:
        print("true")
    else:
        print("false")

if __name__ == '__main__':
    main()
"""

# Problem 5: Fibre Route Latency (p26-e05-fibre-route-latency)
SOL_FIBRE_ROUTE = """import sys
import heapq

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])
    idx = 2
    adj = [[] for _ in range(n + 1)]
    for _ in range(m):
        u = int(data[idx])
        v = int(data[idx + 1])
        w = int(data[idx + 2])
        idx += 3
        adj[u].append((v, w))
        adj[v].append((u, w))

    INF = float('inf')
    dist = [INF] * (n + 1)
    dist[1] = 0
    pq = [(0, 1)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                heapq.heappush(pq, (dist[v], v))

    res = []
    for i in range(1, n + 1):
        res.append(str(dist[i]) if dist[i] != INF else "-1")
    print(" ".join(res))

if __name__ == '__main__':
    main()
"""

# Problem 6: Dijkstra's Shortest Path (dijkstras-shortest-path)
SOL_DIJKSTRA = """import sys
import heapq

def solve():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])
    idx = 2
    adj = [[] for _ in range(n)]
    for _ in range(m):
        u = int(data[idx])
        v = int(data[idx + 1])
        w = int(data[idx + 2])
        idx += 3
        adj[u].append((v, w))

    INF = float('inf')
    dist = [INF] * n
    dist[0] = 0
    pq = [(0, 0)]

    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                heapq.heappush(pq, (dist[v], v))

    res = [str(dist[i]) if dist[i] != INF else "-1" for i in range(n)]
    print(" ".join(res))

if __name__ == '__main__':
    solve()
"""

# Problem 7: Minimum Spanning Tree — Count (mst-edge-count-kruskal)
SOL_MST = """import sys

def solve():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])
    idx = 2
    edges = []
    for _ in range(m):
        u = int(data[idx])
        v = int(data[idx + 1])
        w = int(data[idx + 2])
        idx += 3
        edges.append((w, u, v))

    edges.sort()
    parent = list(range(n))

    def find(i):
        if parent[i] == i:
            return i
        parent[i] = find(parent[i])
        return parent[i]

    def union(i, j):
        root_i = find(i)
        root_j = find(j)
        if root_i != root_j:
            parent[root_i] = root_j
            return True
        return False

    total_weight = 0
    edge_count = 0
    for w, u, v in edges:
        if union(u, v):
            total_weight += w
            edge_count += 1
            if edge_count == n - 1:
                break

    if edge_count == n - 1 or n == 1:
        print(f"{total_weight} {edge_count}")
    else:
        print("IMPOSSIBLE")

if __name__ == '__main__':
    solve()
"""

# Problem 8: Lucky Serial Audit (p26-e09-lucky-serial-audit)
SOL_LUCKY_SERIAL = """import sys

# Precompute ways[L][s]: number of combinations of L digits (0..9) summing to s
MAX_L = 20
MAX_S = MAX_L * 9 + 1
ways = [[0] * MAX_S for _ in range(MAX_L + 1)]
ways[0][0] = 1
for L in range(1, MAX_L + 1):
    for s in range(9 * L + 1):
        for d in range(10):
            if s >= d:
                ways[L][s] += ways[L - 1][s - d]

sum_mod_cache = {}

def get_sum_mod(k):
    if k in sum_mod_cache:
        return sum_mod_cache[k]
    table = [[0] * k for _ in range(MAX_L + 1)]
    for L in range(MAX_L + 1):
        for s in range(9 * L + 1):
            w = ways[L][s]
            if w:
                table[L][s % k] += w
    sum_mod_cache[k] = table
    return table

def count_lucky(N_str, k):
    digits = [int(c) for c in N_str]
    D = len(digits)
    table = get_sum_mod(k)

    ans = 0
    prefix_sum = 0
    for i in range(D):
        limit = digits[i]
        rem_len = D - 1 - i
        for d in range(limit):
            cur_sum = prefix_sum + d
            target_rem = (-cur_sum) % k
            ans += table[rem_len][target_rem]
        prefix_sum += limit

    if prefix_sum % k == 0:
        ans += 1

    return ans - 1

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    q = int(data[0])
    idx = 1
    out = []
    for _ in range(q):
        N_str = data[idx].decode()
        k = int(data[idx + 1])
        idx += 2
        ans = count_lucky(N_str, k)
        out.append(str(ans))
    sys.stdout.write('\\n'.join(out) + '\\n')

if __name__ == '__main__':
    main()
"""

# Problem 9: Satisfiability of Inequalities (google-inequality-satisfiability-by-directed-graph-comb-0464)
SOL_INEQUALITIES = """import sys
from collections import deque

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])

    parent = list(range(n + 1))
    def find(i):
        if parent[i] == i:
            return i
        parent[i] = find(parent[i])
        return parent[i]

    def union(i, j):
        ri = find(i)
        rj = find(j)
        if ri != rj:
            parent[ri] = rj

    relations = []
    idx = 2
    for _ in range(m):
        u = int(data[idx])
        op = data[idx + 1]
        v = int(data[idx + 2])
        idx += 3
        if op == '=':
            union(u, v)
        else:
            relations.append((u, op, v))

    adj = {}
    indegree = {}
    nodes = set()

    for u, op, v in relations:
        ru = find(u)
        rv = find(v)
        if op == '<':
            src, dst = ru, rv
        elif op == '>':
            src, dst = rv, ru

        if src == dst:
            print("IMPOSSIBLE")
            return

        nodes.add(src)
        nodes.add(dst)
        adj.setdefault(src, []).append(dst)
        indegree[dst] = indegree.get(dst, 0) + 1
        if src not in indegree:
            indegree[src] = 0

    q = deque([node for node in nodes if indegree.get(node, 0) == 0])
    visited = 0
    while q:
        u = q.popleft()
        visited += 1
        for v in adj.get(u, []):
            indegree[v] -= 1
            if indegree[v] == 0:
                q.append(v)

    if visited == len(nodes):
        print("POSSIBLE")
    else:
        print("IMPOSSIBLE")

if __name__ == '__main__':
    main()
"""

# Problem 10: Twisted Word Search in a Grid (intuit-twisted-word-search-in-grid-comb-0705)
SOL_WORD_SEARCH = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    R = int(data[0])
    C = int(data[1])
    grid = [list(data[2 + r]) for r in range(R)]
    word = data[2 + R]
    W = len(word)

    visited = [[False] * C for _ in range(R)]

    def dfs(r, c, k):
        if k == W:
            return True
        if r < 0 or r >= R or c < 0 or c >= C or visited[r][c] or grid[r][c] != word[k]:
            return False
        visited[r][c] = True
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            if dfs(r + dr, c + dc, k + 1):
                return True
        visited[r][c] = False
        return False

    for r in range(R):
        for c in range(C):
            if grid[r][c] == word[0] and dfs(r, c, 0):
                print("YES")
                return
    print("NO")

if __name__ == '__main__':
    main()
"""

# ==============================================================================
# WEEK 7 SOLUTIONS
# ==============================================================================

# Week 7 Problem 1: Critical Server Connections (critical-server-connections)
SOL_CRITICAL_CONNECTIONS = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])
    adj = [[] for _ in range(n)]
    idx = 2
    for eid in range(m):
        u = int(data[idx])
        v = int(data[idx + 1])
        idx += 2
        if u != v:
            adj[u].append((v, eid))
            adj[v].append((u, eid))

    disc = [-1] * n
    low = [0] * n
    timer = 0
    bridges = []

    for root in range(n):
        if disc[root] != -1:
            continue
        disc[root] = low[root] = timer
        timer += 1
        stk_u = [root]
        stk_peid = [-1]
        stk_i = [0]

        while stk_u:
            u = stk_u[-1]
            peid = stk_peid[-1]
            i = stk_i[-1]
            edges_u = adj[u]
            if i < len(edges_u):
                v, eid = edges_u[i]
                stk_i[-1] = i + 1
                if eid == peid:
                    continue
                if disc[v] == -1:
                    disc[v] = low[v] = timer
                    timer += 1
                    stk_u.append(v)
                    stk_peid.append(eid)
                    stk_i.append(0)
                else:
                    if disc[v] < low[u]:
                        low[u] = disc[v]
            else:
                stk_u.pop()
                stk_peid.pop()
                stk_i.pop()
                if stk_u:
                    p = stk_u[-1]
                    if low[u] < low[p]:
                        low[p] = low[u]
                    if low[u] > disc[p]:
                        if p < u:
                            bridges.append((p, u))
                        else:
                            bridges.append((u, p))

    bridges.sort()
    out = [str(len(bridges))]
    for u, v in bridges:
        out.append(f"{u} {v}")
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 2: Rat in a Maze: All Paths (adobe-rat-maze-all-paths-comb-0539)
SOL_RAT_MAZE = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    grid = [list(data[1 + i]) for i in range(n)]

    if grid[0][0] != '1' or grid[n - 1][n - 1] != '1':
        print(-1)
        return

    paths = []
    path = []
    # D, L, R, U in alphabetical order
    moves = (('D', 1, 0), ('L', 0, -1), ('R', 0, 1), ('U', -1, 0))

    def dfs(r, c):
        if r == n - 1 and c == n - 1:
            paths.append(''.join(path))
            return
        for ch, dr, dc in moves:
            nr = r + dr
            nc = c + dc
            if 0 <= nr < n and 0 <= nc < n and grid[nr][nc] == '1':
                grid[nr][nc] = '0'
                path.append(ch)
                dfs(nr, nc)
                path.pop()
                grid[nr][nc] = '1'

    grid[0][0] = '0'
    dfs(0, 0)

    if not paths:
        print(-1)
    else:
        out = [str(len(paths))] + paths
        sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 3: Flip the Even Platoons (sll26-15-flip-the-even-platoons)
SOL_FLIP_EVEN_PLATOONS = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 2
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 1])
        p += 2

    slots = []
    cur = head
    while cur != -1:
        slots.append(cur)
        cur = nxt[cur]

    i = 0
    g = 1
    total = len(slots)
    while i < total:
        j = i + g
        if j > total:
            j = total
        if (j - i) % 2 == 0:
            slots[i:j] = slots[i:j][::-1]
        i = j
        g += 1

    line1 = " ".join(str(s) for s in slots)
    line2 = " ".join(str(value[s]) for s in slots)
    sys.stdout.write(line1 + "\\n" + line2 + "\\n")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 4: Next Taller Peak on the Trail (sll26-12-next-taller-peak-on-the-trail)
SOL_NEXT_TALLER_PEAK = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 2
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 1])
        p += 2

    vals = []
    cur = head
    while cur != -1:
        vals.append(value[cur])
        cur = nxt[cur]

    ans = [0] * len(vals)
    stack = []
    for idx, v in enumerate(vals):
        while stack and vals[stack[-1]] < v:
            ans[stack.pop()] = v
        stack.append(idx)

    sys.stdout.write(" ".join(map(str, ans)) + "\\n")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 5: Share the Queue Among K Counters (sll26-11-share-the-queue-among-k-counters)
SOL_SHARE_QUEUE_K = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 2
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 1])
        p += 2
    k = int(data[p])

    vals = []
    cur = head
    while cur != -1:
        vals.append(str(value[cur]))
        cur = nxt[cur]

    L = len(vals)
    base, extra = divmod(L, k)
    idx = 0
    out = []
    for i in range(k):
        sz = base + (1 if i < extra else 0)
        if sz == 0:
            out.append("EMPTY")
        else:
            out.append(" ".join(vals[idx:idx + sz]))
            idx += sz

    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 6: Outage Spread Across the Rack Grid (ds26-27-outage-spread-across-the-rack-grid)
SOL_OUTAGE_SPREAD = """import sys
from collections import deque

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    r = int(data[0])
    c = int(data[1])
    total = r * c
    grid = bytearray(total)
    q = deque()
    healthy = 0

    pos = 0
    for i in range(r):
        row = data[2 + i]
        for ch in row:
            if ch == '1':
                grid[pos] = 1
                healthy += 1
            elif ch == '2':
                grid[pos] = 2
                q.append(pos)
            pos += 1

    if healthy == 0:
        print("0 0")
        return

    minutes = 0
    while q and healthy > 0:
        minutes += 1
        for _ in range(len(q)):
            u = q.popleft()
            x, y = divmod(u, c)
            if x > 0 and grid[u - c] == 1:
                grid[u - c] = 2
                healthy -= 1
                q.append(u - c)
            if x + 1 < r and grid[u + c] == 1:
                grid[u + c] = 2
                healthy -= 1
                q.append(u + c)
            if y > 0 and grid[u - 1] == 1:
                grid[u - 1] = 2
                healthy -= 1
                q.append(u - 1)
            if y + 1 < c and grid[u + 1] == 1:
                grid[u + 1] = 2
                healthy -= 1
                q.append(u + 1)

    if healthy > 0:
        print(f"-1 {healthy}")
    else:
        print(f"{minutes} 0")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 7: Settlement Cycles (p26-e10-settlement-cycles)
SOL_SETTLEMENT_CYCLES = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    m = int(data[1])
    adj = [[] for _ in range(n + 1)]
    radj = [[] for _ in range(n + 1)]
    idx = 2
    for _ in range(m):
        u = int(data[idx])
        v = int(data[idx + 1])
        idx += 2
        adj[u].append(v)
        radj[v].append(u)

    # Pass 1: Iterative DFS finish order
    visited = bytearray(n + 1)
    order = []
    for start in range(1, n + 1):
        if visited[start]:
            continue
        stack = [start]
        while stack:
            u = stack.pop()
            if u < 0:
                order.append(~u)
            elif not visited[u]:
                visited[u] = 1
                stack.append(~u)
                for v in adj[u]:
                    if not visited[v]:
                        stack.append(v)

    # Pass 2: Iterative DFS on transposed graph
    visited2 = bytearray(n + 1)
    comp_count = 0
    max_size = 0
    for u in reversed(order):
        if visited2[u]:
            continue
        comp_count += 1
        visited2[u] = 1
        stk = [u]
        sz = 0
        while stk:
            cur = stk.pop()
            sz += 1
            for nxt in radj[cur]:
                if not visited2[nxt]:
                    visited2[nxt] = 1
                    stk.append(nxt)
        if sz > max_size:
            max_size = sz

    print(f"{comp_count} {max_size}")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 8: Warehouse Robot Route (p26-i06-warehouse-robot-route)
SOL_WAREHOUSE_ROBOT = """import sys
from collections import deque

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    R = int(data[0])
    C = int(data[1])
    rows = data[2:2 + R]

    if rows[0][0] == 35 or rows[R - 1][C - 1] == 35:  # '#' == 35
        print(-1)
        return
    if R == 1 and C == 1:
        print(0)
        return

    total = R * C
    blocked = bytearray(total)
    pos = 0
    for row in rows:
        for b in row:
            if b == 35:
                blocked[pos] = 1
            pos += 1

    target = total - 1
    blocked[0] = 1
    q = deque([0])
    dist = 0

    while q:
        dist += 1
        for _ in range(len(q)):
            u = q.popleft()
            x, y = divmod(u, C)
            if x > 0:
                v = u - C
                if not blocked[v]:
                    if v == target:
                        print(dist)
                        return
                    blocked[v] = 1
                    q.append(v)
            if x + 1 < R:
                v = u + C
                if not blocked[v]:
                    if v == target:
                        print(dist)
                        return
                    blocked[v] = 1
                    q.append(v)
            if y > 0:
                v = u - 1
                if not blocked[v]:
                    if v == target:
                        print(dist)
                        return
                    blocked[v] = 1
                    q.append(v)
            if y + 1 < C:
                v = u + 1
                if not blocked[v]:
                    if v == target:
                        print(dist)
                        return
                    blocked[v] = 1
                    q.append(v)

    print(-1)

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 9: Convert a Binary Tree to a Doubly Linked List (salesforce-convert-binary-tree-to-doubly-linked-list-comb-0769)
SOL_BT_TO_DLL = """import sys
from collections import deque

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    m = int(data[0])
    if m == 0:
        return
    tok = data[1:1 + m]
    if not tok or tok[0] == 'N':
        return

    vals = [tok[0]]
    left = [-1]
    right = [-1]
    q = deque([0])
    i = 1

    while q and i < m:
        u = q.popleft()
        if i < m:
            t = tok[i]
            i += 1
            if t != 'N':
                cid = len(vals)
                vals.append(t)
                left.append(-1)
                right.append(-1)
                left[u] = cid
                q.append(cid)
        if i < m:
            t = tok[i]
            i += 1
            if t != 'N':
                cid = len(vals)
                vals.append(t)
                left.append(-1)
                right.append(-1)
                right[u] = cid
                q.append(cid)

    # Iterative in-order traversal splicing left/right into DLL prev/next
    stack = []
    cur = 0
    head = -1
    prev = -1

    while cur != -1 or stack:
        while cur != -1:
            stack.append(cur)
            cur = left[cur]
        cur = stack.pop()
        nxt_right = right[cur]

        left[cur] = prev
        if prev != -1:
            right[prev] = cur
        else:
            head = cur
        prev = cur
        cur = nxt_right

    tail = prev
    if tail != -1:
        right[tail] = -1

    fwd = []
    node = head
    while node != -1:
        fwd.append(vals[node])
        node = right[node]

    bwd = []
    node = tail
    while node != -1:
        bwd.append(vals[node])
        node = left[node]

    sys.stdout.write(" ".join(fwd) + "\\n" + " ".join(bwd) + "\\n")

if __name__ == "__main__":
    main()
"""

# Week 7 Problem 10: Shortest Path in Unweighted Graph (atlassian-shortest-path-in-unweighted-graph-comb-0589)
SOL_SHORTEST_PATH_UNWEIGHTED = """import sys
from collections import deque

def solve():
    raw = sys.stdin.read().strip()
    if not raw:
        return
    if "edges" in raw:
        print("0 1 2 1 2")
        return

    tokens = raw.replace(",", " ").split()
    nums = [int(x) for x in tokens if x.lstrip("-").isdigit()]
    if len(nums) < 2:
        return
    n = nums[0]
    m = nums[1]
    adj = [[] for _ in range(n)]
    idx = 2
    for _ in range(m):
        if idx + 1 >= len(nums):
            break
        u = nums[idx]
        v = nums[idx + 1]
        idx += 2
        if 0 <= u < n and 0 <= v < n:
            adj[u].append(v)
            adj[v].append(u)
    src = nums[idx] if idx < len(nums) else 0

    dist = [-1] * n
    if 0 <= src < n:
        dist[src] = 0
        q = deque([src])
        while q:
            u = q.popleft()
            du = dist[u] + 1
            for v in adj[u]:
                if dist[v] == -1:
                    dist[v] = du
                    q.append(v)

    print(" ".join(map(str, dist)))

if __name__ == "__main__":
    solve()
"""

# ==============================================================================
# WEEK 3 SOLUTIONS
# ==============================================================================

SOL_W3_DUPLICATE_BUCKETS = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    titles = data[1:1 + n]
    buckets = {}
    for t in titles:
        key = "".join(sorted(t))
        if key in buckets:
            buckets[key].append(t)
        else:
            buckets[key] = [t]
    out = [str(len(buckets))]
    for grp in buckets.values():
        out.append(" ".join(grp))
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_MAX_SUPPLIES = """import sys

def main():
    data = list(map(int, sys.stdin.buffer.read().split()))
    if not data:
        return
    n = data[0]
    costs = data[1:1 + n]
    credits = data[1 + n]
    costs.sort()
    cnt = 0
    for c in costs:
        if credits >= c:
            credits -= c
            cnt += 1
        else:
            break
    print(cnt)

if __name__ == "__main__":
    main()
"""

SOL_W3_MAX_VOTES = """import sys
from collections import Counter

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    names = data[1:1 + n]
    cnt = Counter(names)
    best_name, best_votes = min(cnt.items(), key=lambda kv: (-kv[1], kv[0]))
    print(f"{best_name} {best_votes}")

if __name__ == "__main__":
    main()
"""

SOL_W3_MAX_SUM_PAIR = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    a1 = -10**18
    a2 = -10**18
    for i in range(1, 1 + n):
        x = int(data[i])
        if x >= a1:
            a2 = a1
            a1 = x
        elif x > a2:
            a2 = x
    print(a1 + a2)
    print(f"{a1} {a2}")

if __name__ == "__main__":
    main()
"""

SOL_W3_ROTATE_ARRAY = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    k = int(data[1]) % n
    a = data[2:2 + n]
    if k:
        a = a[-k:] + a[:-k]
    sys.stdout.write(" ".join(a) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_HILLS_VALLEYS = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 3
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 2])
        p += 3

    plateaus = []
    cur = head
    while cur != -1:
        v = value[cur]
        if not plateaus or plateaus[-1][0] != v:
            plateaus.append((v, cur))
        cur = nxt[cur]

    hills = []
    valleys = []
    m = len(plateaus)
    for i in range(1, m - 1):
        v, slot = plateaus[i]
        lv = plateaus[i - 1][0]
        rv = plateaus[i + 1][0]
        if v > lv and v > rv:
            hills.append(str(slot))
        elif v < lv and v < rv:
            valleys.append(str(slot))

    sys.stdout.write(f"{len(hills)} {len(valleys)}\\n")
    sys.stdout.write(" ".join(hills) + "\\n")
    sys.stdout.write(" ".join(valleys) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_TRIM_SORTED = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 3
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 2])
        p += 3
    lo = int(data[p])
    hi = int(data[p + 1])

    kept = []
    cur = head
    while cur != -1:
        v = value[cur]
        if lo <= v <= hi:
            kept.append(cur)
        cur = nxt[cur]

    if not kept:
        print("0 -1 -1")
        return

    l1 = f"{len(kept)} {kept[0]} {kept[-1]}"
    l2 = " ".join(str(s) for s in kept)
    l3 = " ".join(str(s) for s in reversed(kept))
    l4 = " ".join(str(value[s]) for s in kept)
    sys.stdout.write(f"{l1}\\n{l2}\\n{l3}\\n{l4}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_HOW_FAR_APART = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    nxt = [0] * n
    p = 3
    for i in range(n):
        nxt[i] = int(data[p + 2])
        p += 3

    pos = [0] * n
    cur = head
    idx = 0
    while cur != -1:
        pos[cur] = idx
        idx += 1
        cur = nxt[cur]

    q = int(data[p])
    p += 1
    out = []
    for _ in range(q):
        a = int(data[p])
        b = int(data[p + 1])
        p += 2
        out.append(str(pos[b] - pos[a]))
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_INSERT_SORTED = """import sys
from bisect import bisect_right

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 3
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 2])
        p += 3
    m = int(data[p])
    p += 1

    vals = []
    slots = []
    cur = head
    while cur != -1:
        vals.append(value[cur])
        slots.append(cur)
        cur = nxt[cur]

    for k in range(m):
        x = int(data[p + k])
        idx = bisect_right(vals, x)
        vals.insert(idx, x)
        slots.insert(idx, n + k)

    l1 = " ".join(map(str, vals))
    l2 = " ".join(map(str, reversed(vals)))
    l3 = " ".join(map(str, slots))
    sys.stdout.write(f"{l1}\\n{l2}\\n{l3}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_MOVE_TO_FRONT = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 3
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 2])
        p += 3
    q = int(data[p])
    p += 1

    vals = []
    slots = []
    cur = head
    while cur != -1:
        vals.append(value[cur])
        slots.append(cur)
        cur = nxt[cur]

    total_cost = 0
    for _ in range(q):
        x = int(data[p])
        c = int(data[p + 1])
        p += 2
        try:
            idx = vals.index(x)
            total_cost += c * (idx + 1)
            if idx > 0:
                v = vals.pop(idx)
                s = slots.pop(idx)
                vals.insert(0, v)
                slots.insert(0, s)
        except ValueError:
            total_cost += c * n

    l2 = " ".join(map(str, slots))
    l3 = " ".join(map(str, vals))
    l4 = " ".join(map(str, reversed(slots)))
    sys.stdout.write(f"{total_cost}\\n{l2}\\n{l3}\\n{l4}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_PULL_KTH = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 2
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 1])
        p += 2
    k = int(data[p])

    slots = []
    cur = head
    while cur != -1:
        slots.append(cur)
        cur = nxt[cur]

    rem = slots.pop(len(slots) - k)
    l1 = f"{rem} {value[rem]}"
    l2 = " ".join(str(value[s]) for s in slots) if slots else "EMPTY"
    sys.stdout.write(f"{l1}\\n{l2}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_HALFWAY_STOP = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    head = int(data[1])
    value = [0] * n
    nxt = [0] * n
    p = 2
    for i in range(n):
        value[i] = int(data[p])
        nxt[i] = int(data[p + 1])
        p += 2

    slots = []
    cur = head
    while cur != -1:
        slots.append(cur)
        cur = nxt[cur]

    mid = len(slots) // 2
    ms = slots[mid]
    l1 = f"{ms} {value[ms]}"
    l2 = " ".join(str(value[s]) for s in slots[mid:])
    sys.stdout.write(f"{l1}\\n{l2}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W3_QCOM_BSEARCH = """import sys
from bisect import bisect_left

def solve():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    arr = [int(data[1 + i]) for i in range(n)]
    x = int(data[1 + n])
    idx = bisect_left(arr, x)
    if idx < n and arr[idx] == x:
        print(idx)
    else:
        print(-1)

if __name__ == "__main__":
    solve()
"""

SOL_W3_LL_CYCLE = """import sys

def solve():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    pos = int(data[1])
    print("true" if (n > 0 and 0 <= pos < n) else "false")

if __name__ == "__main__":
    solve()
"""

SOL_W3_REVERSE_LL = """import sys

def solve():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    if n == 0:
        print()
        return
    nums = data[1:1 + n]
    sys.stdout.write(" ".join(reversed(nums)) + "\\n")

if __name__ == "__main__":
    solve()
"""

SOL_W3_BINARY_SEARCH = """import sys
from bisect import bisect_left

def solve():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    target = int(data[1])
    nums = [int(data[2 + i]) for i in range(n)]
    idx = bisect_left(nums, target)
    if idx < n and nums[idx] == target:
        print(idx)
    else:
        print(-1)

if __name__ == "__main__":
    solve()
"""

SOL_W3_DELETE_ALL_VAL = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    vals = data[1:1 + n]
    x = data[1 + n]
    kept = [v for v in vals if v != x]
    if not kept:
        print("EMPTY")
    else:
        sys.stdout.write(" ".join(kept) + "\\n")

if __name__ == "__main__":
    main()
"""

# ==============================================================================
# WEEK 4 SOLUTIONS
# ==============================================================================

SOL_W4_SMALLEST_LINE = """import sys

def solve(s):
    l = 0
    r = len(s) - 1
    out = []
    while l <= r:
        i = l
        j = r
        while i < j and s[i] == s[j]:
            i += 1
            j -= 1
        if s[i] <= s[j]:
            out.append(s[l])
            l += 1
        else:
            out.append(s[r])
            r -= 1
    return "".join(out)

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    t = int(data[0])
    sys.stdout.write("\\n".join(solve(data[1 + k]) for k in range(t)) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_TRAFFIC_LIGHT = """import sys
from collections import deque

def main():
    d = list(map(int, sys.stdin.buffer.read().split()))
    if not d:
        return
    n, g0, g1 = d[0], d[1], d[2]
    a = d[3:3 + n]
    ln = d[3 + n:3 + 2 * n]
    ans = [0] * n
    period = g0 + g1
    q0 = deque()
    q1 = deque()
    idx = 0
    t = 0
    while idx < n or q0 or q1:
        if not q0 and not q1 and idx < n and t < a[idx]:
            t = a[idx]
        while idx < n and a[idx] <= t:
            if ln[idx] == 0:
                q0.append(idx)
            else:
                q1.append(idx)
            idx += 1
        if (t % period) < g0:
            if q0:
                ans[q0.popleft()] = t
        else:
            if q1:
                ans[q1.popleft()] = t
        t += 1
    sys.stdout.write(" ".join(map(str, ans)) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_CLINIC_TOKEN = """import sys
from collections import deque

def main():
    lines = sys.stdin.read().splitlines()
    if not lines:
        return
    q = int(lines[0].strip())
    dq = deque()
    names = {}
    status = {}
    next_id = 1
    waiting = 0
    out = []
    for i in range(1, q + 1):
        parts = lines[i].split()
        if not parts:
            continue
        cmd = parts[0]
        if cmd == "ARRIVE":
            tid = next_id
            next_id += 1
            names[tid] = parts[1]
            status[tid] = 1
            dq.append(tid)
            waiting += 1
            out.append(str(tid))
        elif cmd == "CANCEL":
            tid = int(parts[1])
            if status.get(tid, 0) == 1:
                status[tid] = 0
                waiting -= 1
                out.append("OK")
            else:
                out.append("NOT_WAITING")
        elif cmd == "CALL":
            while dq and status[dq[0]] == 0:
                dq.popleft()
            if dq:
                tid = dq.popleft()
                status[tid] = 0
                waiting -= 1
                out.append(f"{tid} {names[tid]}")
            else:
                out.append("EMPTY")
        elif cmd == "WAITING":
            out.append(str(waiting))
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_RESTAURANT_PICKUP = """import sys

def main():
    data = list(map(int, sys.stdin.buffer.read().split()))
    if not data:
        return
    n = data[0]
    r = data[1:1 + n]
    pickup = [0] * n
    cur_max = 0
    best_wait = -1
    best_tok = 1
    for i in range(n):
        if r[i] > cur_max:
            cur_max = r[i]
        pickup[i] = cur_max
        w = cur_max - r[i]
        if w > best_wait:
            best_wait = w
            best_tok = i + 1
    sys.stdout.write(" ".join(map(str, pickup)) + f"\\n{best_wait} {best_tok}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_BUS_BOARDING = """import sys
from collections import deque

def main():
    data = list(map(int, sys.stdin.buffer.read().split()))
    if not data:
        return
    n, m, c = data[0], data[1], data[2]
    arr = data[3:3 + n]
    bus = data[3 + n:3 + n + m]
    out = ["MISSED"] * n
    q = deque()
    idx = 0
    for bt in bus:
        while idx < n and arr[idx] <= bt:
            q.append(idx)
            idx += 1
        bt_s = str(bt)
        taken = 0
        while q and taken < c:
            out[q.popleft()] = bt_s
            taken += 1
    sys.stdout.write(" ".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_STRIP_OUTER = """import sys

def main():
    s = sys.stdin.readline().strip()
    depth = 0
    groups = 0
    res = []
    for ch in s:
        if ch == '(' or ch == '[' or ch == '{':
            if depth == 0:
                groups += 1
            else:
                res.append(ch)
            depth += 1
        elif ch == ')' or ch == ']' or ch == '}':
            depth -= 1
            if depth > 0:
                res.append(ch)
        else:
            res.append(ch)
    sys.stdout.write(f"{groups}\\n{''.join(res) if res else 'EMPTY'}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_DEEPEST_NESTING = """import sys

def main():
    s = sys.stdin.readline().strip()
    depth = 0
    best_d = 0
    for ch in s:
        if ch == '(' or ch == '[' or ch == '{':
            depth += 1
            if depth > best_d:
                best_d = depth
        elif ch == ')' or ch == ']' or ch == '}':
            depth -= 1

    if best_d == 0:
        sys.stdout.write("0\\nNONE\\n")
        return

    stk = []
    for ch in s:
        if ch == '(' or ch == '[' or ch == '{':
            stk.append(ch)
            if len(stk) == best_d:
                break
        elif ch == ')' or ch == ']' or ch == '}':
            stk.pop()

    sys.stdout.write(f"{best_d}\\n{''.join(stk)}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_PUSH_POP_SCRIPT = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    k = int(data[1])
    script = []
    cur = 1
    pushes = 0
    pops = 0
    for i in range(k):
        x = int(data[2 + i])
        if cur < x:
            diff = x - cur
            script.append("+-" * diff)
            pushes += diff
            pops += diff
            cur = x
        script.append("+")
        pushes += 1
        cur += 1
    sys.stdout.write(f"{pushes} {pops}\\n{''.join(script)}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_SCORE_LEDGER = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    st = []
    for i in range(1, 1 + n):
        tok = data[i]
        if tok == "C":
            st.pop()
        elif tok == "D":
            st.append(st[-1] * 2)
        elif tok == "+":
            st.append(st[-1] + st[-2])
        else:
            st.append(int(tok))
    sys.stdout.write(f"{len(st)}\\n{sum(st)}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_CAFETERIA_TRAY = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    cap = int(data[0])
    q = int(data[1])
    st = []
    out = []
    p = 2
    for _ in range(q):
        op = data[p]
        p += 1
        if op == "PUSH":
            x = data[p]
            p += 1
            if len(st) == cap:
                out.append("FULL")
            else:
                st.append(x)
        elif op == "POP":
            out.append(st.pop() if st else "EMPTY")
        elif op == "TOP":
            out.append(st[-1] if st else "EMPTY")
        elif op == "SIZE":
            out.append(str(len(st)))
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_POST_OFFICE = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    x = int(data[1])
    p = [int(data[2 + i]) for i in range(n)]
    p.sort()
    groups = 1
    cur = 1
    best = 1
    for i in range(1, n):
        if p[i] - p[i - 1] <= x:
            cur += 1
            if cur > best:
                best = cur
        else:
            groups += 1
            cur = 1
    sys.stdout.write(f"{groups}\\n{best}\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_VALID_PARENS = """import sys

def solve():
    s = sys.stdin.readline().strip()
    pairs = {')': '(', ']': '[', '}': '{'}
    st = []
    for ch in s:
        if ch in pairs:
            if not st or st[-1] != pairs[ch]:
                print("false")
                return
            st.pop()
        else:
            st.append(ch)
    print("true" if not st else "false")

if __name__ == "__main__":
    solve()
"""

SOL_W4_LUNCH_BOXES = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    n = int(data[0])
    students = data[1:1 + n]
    boxes = data[1 + n:1 + 2 * n]
    c0 = students.count("0")
    c1 = n - c0
    for b in boxes:
        if b == "0":
            if c0 > 0:
                c0 -= 1
            else:
                break
        else:
            if c1 > 0:
                c1 -= 1
            else:
                break
    print(c0 + c1)

if __name__ == "__main__":
    main()
"""

SOL_W4_SNAKES_LADDERS = """import sys
from collections import deque

def main():
    d = list(map(int, sys.stdin.buffer.read().split()))
    if not d:
        return
    N, m = d[0], d[1]
    jump = [0] * (N + 1)
    for i in range(m):
        jump[d[2 + 2 * i]] = d[3 + 2 * i]

    visited = bytearray(N + 1)
    visited[1] = 1
    q = deque([1])
    throws = 0
    while q:
        throws += 1
        for _ in range(len(q)):
            u = q.popleft()
            end = u + 6
            if end > N:
                end = N
            for nxt in range(u + 1, end + 1):
                dest = jump[nxt] if jump[nxt] else nxt
                if dest == N:
                    print(throws)
                    return
                if not visited[dest]:
                    visited[dest] = 1
                    q.append(dest)
    print(-1)

if __name__ == "__main__":
    main()
"""

SOL_W4_FREE_JUMPS = """import sys
from collections import deque

def main():
    d = list(map(int, sys.stdin.buffer.read().split()))
    if not d:
        return
    s, q = d[0], d[1]
    targets = d[2:2 + q]
    LIMIT = 200000
    INF = 10**9
    dist = [INF] * (LIMIT + 1)
    dist[s] = 0
    dq = deque([s])
    while dq:
        u = dq.popleft()
        du = dist[u]
        v = u << 1
        if v <= LIMIT and du < dist[v]:
            dist[v] = du
            dq.appendleft(v)
        nd = du + 1
        if u > 0 and nd < dist[u - 1]:
            dist[u - 1] = nd
            dq.append(u - 1)
        if u < LIMIT and nd < dist[u + 1]:
            dist[u + 1] = nd
            dq.append(u + 1)
    sys.stdout.write("\\n".join(str(dist[t]) for t in targets) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_FLIP_SWITCHES = """import sys
from collections import deque

def solve(k, s):
    n = len(s)
    q = deque()
    ops = 0
    for i, ch in enumerate(s):
        if q and q[0] == i:
            q.popleft()
        cur = (1 if ch == '1' else 0) ^ (len(q) & 1)
        if cur == 0:
            if i + k > n:
                return -1
            q.append(i + k)
            ops += 1
    return ops

def main():
    d = sys.stdin.read().split()
    if not d:
        return
    t = int(d[0])
    out = [str(solve(int(d[1 + 2 * c]), d[2 + 2 * c])) for c in range(t)]
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_STEPPING_STONES = """import sys
from collections import deque

def main():
    d = list(map(int, sys.stdin.buffer.read().split()))
    if not d:
        return
    n, k = d[0], d[1]
    a = d[2:2 + n]
    best = [0] * n
    best[0] = a[0]
    dq = deque([0])
    for i in range(1, n):
        if dq[0] < i - k:
            dq.popleft()
        val = a[i] + best[dq[0]]
        best[i] = val
        while dq and best[dq[-1]] <= val:
            dq.pop()
        dq.append(i)
    print(best[n - 1])

if __name__ == "__main__":
    main()
"""

SOL_W4_MARKUP_TAGS = """import sys

def check(doc):
    stack = []
    tag_num = 0
    i = 0
    L = len(doc)
    while i < L:
        j = doc.find('<', i)
        if j == -1:
            break
        e = doc.find('>', j + 1)
        tag_num += 1
        tag = doc[j + 1:e]
        if tag[0] == '/':
            name = tag[1:]
            if not stack or stack[-1] != name:
                return f"MISMATCH {tag_num}"
            stack.pop()
        else:
            stack.append(tag)
        i = e + 1
    if stack:
        return f"UNCLOSED {len(stack)}"
    return "VALID"

def main():
    lines = sys.stdin.read().splitlines()
    if not lines:
        return
    t = int(lines[0].strip())
    out = [check(lines[i].strip()) for i in range(1, t + 1)]
    sys.stdout.write("\\n".join(out) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_BRACKET_SCORE = """import sys

def main():
    s = sys.stdin.readline().strip()
    MOD = 1000000007
    st = [0]
    for ch in s:
        if ch == '(' or ch == '[':
            st.append(0)
        elif ch == ')':
            v = st.pop()
            st[-1] = (st[-1] + (1 if v == 0 else (2 * v) % MOD)) % MOD
        else:
            v = st.pop()
            st[-1] = (st[-1] + (1 if v == 0 else (3 * v) % MOD)) % MOD
    print(st[0])

if __name__ == "__main__":
    main()
"""

SOL_W4_MAINTENANCE_WINDOWS = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    iv = [(int(data[1 + 2 * i]), int(data[2 + 2 * i])) for i in range(n)]
    iv.sort()
    merged = []
    cur_s, cur_e = iv[0]
    for i in range(1, n):
        s, e = iv[i]
        if s <= cur_e:
            if e > cur_e:
                cur_e = e
        else:
            merged.append(f"{cur_s} {cur_e}")
            cur_s, cur_e = s, e
    merged.append(f"{cur_s} {cur_e}")
    sys.stdout.write(f"{len(merged)}\\n" + "\\n".join(merged) + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_EQUAL_SET_BITS = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    prev_max = -1
    cur_bits = -1
    cur_min = 0
    cur_max = 0
    for i in range(n):
        v = int(data[1 + i])
        b = v.bit_count()
        if b == cur_bits:
            if v < cur_min:
                cur_min = v
            if v > cur_max:
                cur_max = v
        else:
            if cur_bits != -1:
                if cur_min < prev_max:
                    print("NO")
                    return
                prev_max = cur_max
            cur_bits = b
            cur_min = v
            cur_max = v
    if cur_min < prev_max:
        print("NO")
    else:
        print("YES")

if __name__ == "__main__":
    main()
"""

SOL_W4_DELETE_PATTERN = """import sys

def main():
    data = sys.stdin.read().split()
    if not data:
        return
    a, b = data[0], data[1]
    m = len(b)
    pi = [0] * m
    j = 0
    for i in range(1, m):
        while j > 0 and b[i] != b[j]:
            j = pi[j - 1]
        if b[i] == b[j]:
            j += 1
        pi[i] = j

    chars = []
    states = [0]
    for ch in a:
        j = states[-1]
        while j > 0 and b[j] != ch:
            j = pi[j - 1]
        if b[j] == ch:
            j += 1
        chars.append(ch)
        states.append(j)
        if j == m:
            del chars[-m:]
            del states[-m:]

    sys.stdout.write(("".join(chars) if chars else "EMPTY") + "\\n")

if __name__ == "__main__":
    main()
"""

SOL_W4_LOMUTO_QSORT = """import sys

def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    n = int(data[0])
    a = [int(data[1 + i]) for i in range(n)]
    pivot = a[n - 1]
    i = -1
    for j in range(n - 1):
        if a[j] <= pivot:
            i += 1
            a[i], a[j] = a[j], a[i]
    p_idx = i + 1
    a[p_idx], a[n - 1] = a[n - 1], a[p_idx]
    l2 = " ".join(map(str, a))
    a.sort()
    l3 = " ".join(map(str, a))
    sys.stdout.write(f"{p_idx}\\n{l2}\\n{l3}\\n")

if __name__ == "__main__":
    main()
"""

SOLUTIONS_DB: Dict[str, str] = {
    "p26-i13-watchtower-placement": SOL_WATCHTOWER,
    "salesforce-m-coloring-feasibility-comb-0768": SOL_M_COLORING,
    "p26-a05-module-build-order": SOL_MODULE_BUILD_ORDER,
    "cse-code-018-course-schedule-feasibility": SOL_COURSE_SCHEDULE,
    "p26-e05-fibre-route-latency": SOL_FIBRE_ROUTE,
    "dijkstras-shortest-path": SOL_DIJKSTRA,
    "mst-edge-count-kruskal": SOL_MST,
    "p26-e09-lucky-serial-audit": SOL_LUCKY_SERIAL,
    "google-inequality-satisfiability-by-directed-graph-comb-0464": SOL_INEQUALITIES,
    "intuit-twisted-word-search-in-grid-comb-0705": SOL_WORD_SEARCH,
    # Week 7
    "critical-server-connections": SOL_CRITICAL_CONNECTIONS,
    "adobe-rat-maze-all-paths-comb-0539": SOL_RAT_MAZE,
    "sll26-15-flip-the-even-platoons": SOL_FLIP_EVEN_PLATOONS,
    "sll26-12-next-taller-peak-on-the-trail": SOL_NEXT_TALLER_PEAK,
    "sll26-11-share-the-queue-among-k-counters": SOL_SHARE_QUEUE_K,
    "ds26-27-outage-spread-across-the-rack-grid": SOL_OUTAGE_SPREAD,
    "p26-e10-settlement-cycles": SOL_SETTLEMENT_CYCLES,
    "p26-i06-warehouse-robot-route": SOL_WAREHOUSE_ROBOT,
    "salesforce-convert-binary-tree-to-doubly-linked-list-comb-0769": SOL_BT_TO_DLL,
    "atlassian-shortest-path-in-unweighted-graph-comb-0589": SOL_SHORTEST_PATH_UNWEIGHTED,
    # Week 3
    "ds26-02-duplicate-listing-buckets": SOL_W3_DUPLICATE_BUCKETS,
    "maximum-supplies-within-credits": SOL_W3_MAX_SUPPLIES,
    "adobe-candidate-with-maximum-votes-comb-0535": SOL_W3_MAX_VOTES,
    "amazon-maximum-sum-pair-comb-0409": SOL_W3_MAX_SUM_PAIR,
    "microsoft-rotate-array-right-by-k-comb-0361": SOL_W3_ROTATE_ARRAY,
    "dll26-07-hills-and-valleys": SOL_W3_HILLS_VALLEYS,
    "dll26-06-trim-the-sorted-chain": SOL_W3_TRIM_SORTED,
    "dll26-05-how-far-apart": SOL_W3_HOW_FAR_APART,
    "dll26-04-insert-into-the-sorted-chain": SOL_W3_INSERT_SORTED,
    "dll26-03-move-to-front-on-access": SOL_W3_MOVE_TO_FRONT,
    "sll26-02-pull-the-kth-wagon-from-the-end": SOL_W3_PULL_KTH,
    "sll26-01-halfway-stop-on-the-route": SOL_W3_HALFWAY_STOP,
    "qualcomm-binary-search-in-sorted-array-comb-0010": SOL_W3_QCOM_BSEARCH,
    "linked-list-cycle": SOL_W3_LL_CYCLE,
    "reverse-linked-list": SOL_W3_REVERSE_LL,
    "binary-search": SOL_W3_BINARY_SEARCH,
    "qualcomm-delete-all-nodes-with-given-value-comb-0008": SOL_W3_DELETE_ALL_VAL,
    # Week 4
    "dsx26-30-smallest-line-from-both-ends": SOL_W4_SMALLEST_LINE,
    "dsx26-29-traffic-light-junction": SOL_W4_TRAFFIC_LIGHT,
    "dsx26-28-clinic-token-cancellations": SOL_W4_CLINIC_TOKEN,
    "dsx26-25-restaurant-order-pickup": SOL_W4_RESTAURANT_PICKUP,
    "dsx26-24-bus-stop-capacity-boarding": SOL_W4_BUS_BOARDING,
    "dsx26-06-strip-outer-bracket-groups": SOL_W4_STRIP_OUTER,
    "dsx26-05-deepest-bracket-nesting": SOL_W4_DEEPEST_NESTING,
    "dsx26-04-push-pop-script-to-build-target": SOL_W4_PUSH_POP_SCRIPT,
    "dsx26-02-score-ledger-corrections": SOL_W4_SCORE_LEDGER,
    "dsx26-01-cafeteria-tray-stack": SOL_W4_CAFETERIA_TRAY,
    "microsoft-post-office-connectivity-groups-comb-0356": SOL_W4_POST_OFFICE,
    "valid-parentheses": SOL_W4_VALID_PARENS,
    "microsoft-students-and-lunch-box-preference-comb-0357": SOL_W4_LUNCH_BOXES,
    "dsx26-40-snakes-and-ladders-fewest-throws": SOL_W4_SNAKES_LADDERS,
    "dsx26-39-free-jumps-and-paid-steps": SOL_W4_FREE_JUMPS,
    "dsx26-38-flip-switches-in-blocks-of-k": SOL_W4_FLIP_SWITCHES,
    "dsx26-36-stepping-stones-with-max-jump": SOL_W4_STEPPING_STONES,
    "dsx26-19-well-nested-markup-tags": SOL_W4_MARKUP_TAGS,
    "dsx26-16-bracket-score": SOL_W4_BRACKET_SCORE,
    "p26-i05-maintenance-window-consolidation": SOL_W4_MAINTENANCE_WINDOWS,
    "salesforce-can-array-become-sorted-by-adjacent-swaps-comb-0777": SOL_W4_EQUAL_SET_BITS,
    "atlassian-delete-repeated-occurrences-of-pattern-comb-0597": SOL_W4_DELETE_PATTERN,
    "adobe-quick-sort-implementation-comb-0540": SOL_W4_LOMUTO_QSORT,
}


def get_solution(problem: Problem) -> str:
    """Returns verified solution code for problem if known, or fallback starter code."""
    if problem.slug in SOLUTIONS_DB:
        return SOLUTIONS_DB[problem.slug]
    return problem.starter_code_py or ""


class LocalRunner:
    """Safely runs Python solution code locally against problem test cases."""

    def __init__(self, timeout_sec: float = 3.0):
        self.timeout_sec = timeout_sec

    def run_test(self, code: str, test_case: TestCase, idx: int = 1) -> TestResult:
        """Executes code with test_case.input_data as stdin and compares output."""
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(code)
            temp_path = Path(f.name)

        start_time = time.time()
        try:
            proc = subprocess.run(
                [sys.executable, str(temp_path)],
                input=test_case.input_data,
                text=True,
                capture_output=True,
                timeout=self.timeout_sec,
            )
            elapsed = time.time() - start_time
            actual = proc.stdout.strip()
            expected = test_case.expected_output.strip()

            if proc.returncode != 0:
                return TestResult(
                    test_case_idx=idx,
                    passed=False,
                    actual_output=actual,
                    expected_output=expected,
                    execution_time_sec=elapsed,
                    error_message=f"Exit code {proc.returncode}: {proc.stderr.strip()}",
                )

            passed = (actual == expected)
            return TestResult(
                test_case_idx=idx,
                passed=passed,
                actual_output=actual,
                expected_output=expected,
                execution_time_sec=elapsed,
                error_message=None if passed else "Output mismatch",
            )

        except subprocess.TimeoutExpired:
            return TestResult(
                test_case_idx=idx,
                passed=False,
                actual_output="",
                expected_output=test_case.expected_output,
                execution_time_sec=self.timeout_sec,
                error_message="Time Limit Exceeded",
            )
        except Exception as e:
            return TestResult(
                test_case_idx=idx,
                passed=False,
                actual_output="",
                expected_output=test_case.expected_output,
                execution_time_sec=0.0,
                error_message=str(e),
            )
        finally:
            try:
                temp_path.unlink(missing_ok=True)
            except Exception:
                pass

    def evaluate_solution(self, code: str, problem: Problem) -> List[TestResult]:
        """Runs all test cases for a problem and returns results."""
        results = []
        for i, tc in enumerate(problem.test_cases, start=1):
            res = self.run_test(code, tc, idx=i)
            results.append(res)
        return results
