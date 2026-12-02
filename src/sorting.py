"""Phase 2a - Parcel prioritisation by sorting.

Merge sort is the chosen algorithm:
  * O(n log n) in the best, average and worst case (quick sort can hit O(n^2)).
  * It is STABLE, so parcels with the same deadline and priority keep the
    order in which they were booked (first come, first served).
Insertion sort and quick sort are kept here only for the runtime comparison.
"""


def priority_key(parcel):
    """Earliest deadline first; among equal deadlines, higher priority first."""
    return (parcel.deadline, -parcel.priority)


def merge_sort(items, key=lambda x: x):
    if len(items) <= 1:
        return list(items)
    mid = len(items) // 2
    left = merge_sort(items[:mid], key)
    right = merge_sort(items[mid:], key)
    return _merge(left, right, key)


def _merge(left, right, key):
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        # "<=" keeps equal elements in original order -> stable
        if key(left[i]) <= key(right[j]):
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


def insertion_sort(items, key=lambda x: x):
    arr = list(items)
    for i in range(1, len(arr)):
        current = arr[i]
        k = key(current)
        j = i - 1
        while j >= 0 and key(arr[j]) > k:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = current
    return arr


def quick_sort(items, key=lambda x: x):
    """Simple (not in-place) quick sort with middle pivot. Not stable."""
    if len(items) <= 1:
        return list(items)
    pivot = key(items[len(items) // 2])
    less = [x for x in items if key(x) < pivot]
    equal = [x for x in items if key(x) == pivot]
    greater = [x for x in items if key(x) > pivot]
    return quick_sort(less, key) + equal + quick_sort(greater, key)


def prioritize_parcels(parcels):
    return merge_sort(parcels, key=priority_key)
