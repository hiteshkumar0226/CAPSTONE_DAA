"""Phase 2b - Box filling with 0/1 knapsack (dynamic programming).

dp[i][w] = best total score using the first i parcels with capacity w.
  dp[i][w] = dp[i-1][w]                                  (skip parcel i)
           = max(dp[i-1][w], dp[i-1][w-wt_i] + val_i)     (take it, if it fits)
Time  O(n * W), space O(n * W) (the full table is kept so we can backtrack
and print it as evidence).
"""


def knapsack_01(parcels, capacity):
    n = len(parcels)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        wt = parcels[i - 1].weight
        val = parcels[i - 1].score()
        for w in range(capacity + 1):
            dp[i][w] = dp[i - 1][w]
            if wt <= w and dp[i - 1][w - wt] + val > dp[i][w]:
                dp[i][w] = dp[i - 1][w - wt] + val

    # Backtrack to find which parcels were chosen
    chosen = []
    w = capacity
    for i in range(n, 0, -1):
        if dp[i][w] != dp[i - 1][w]:
            chosen.append(parcels[i - 1])
            w -= parcels[i - 1].weight
    chosen.reverse()
    return dp[n][capacity], chosen, dp


def knapsack_value_only(parcels, capacity):
    """Space-optimised 1-D version, O(W) memory. Used as an optimisation
    suggestion / benchmark; it cannot recover the chosen set by itself."""
    dp = [0] * (capacity + 1)
    for p in parcels:
        wt, val = p.weight, p.score()
        for w in range(capacity, wt - 1, -1):
            if dp[w - wt] + val > dp[w]:
                dp[w] = dp[w - wt] + val
    return dp[capacity]


def greedy_by_ratio(parcels, capacity):
    """Greedy baseline (score/weight). Fast but NOT always optimal for 0/1."""
    order = sorted(parcels, key=lambda p: p.score() / p.weight, reverse=True)
    total, used, chosen = 0, 0, []
    for p in order:
        if used + p.weight <= capacity:
            chosen.append(p)
            used += p.weight
            total += p.score()
    return total, chosen


def format_dp_table(dp, parcels, capacity):
    """Return the DP table as text (rows = parcels, columns = capacity)."""
    cell = max(3, len(str(dp[-1][-1])) + 1)
    head = "item".ljust(12) + "".join(str(w).rjust(cell) for w in range(capacity + 1))
    lines = [head, "-" * len(head)]
    lines.append("0 (none)".ljust(12) + "".join(str(v).rjust(cell) for v in dp[0]))
    for i, p in enumerate(parcels, start=1):
        label = f"{i} {p.parcel_id}"
        lines.append(label.ljust(12) + "".join(str(v).rjust(cell) for v in dp[i]))
    return "\n".join(lines)
