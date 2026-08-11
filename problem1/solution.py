def middle_two_digits(n: int) -> int:
    term = "1"

    for _ in range(n - 1):
        encoded = []
        start = 0

        while start < len(term):
            end = start + 1
            while end < len(term) and term[end] == term[start]:
                end += 1

            encoded.extend((str(end - start), term[start]))
            start = end

        term = "".join(encoded)

    middle = len(term) // 2
    return int(term[middle - 1 : middle + 1])


if __name__ == "__main__":
    n = int(input())
    print(middle_two_digits(n))
