"""Factor up to 128 integers below 2**62, as fast as pure Python allows.

Pipeline per number:
  1. strip factors of two with one bit trick, then trial-divide by the
     odd primes below 1000;
  2. prove primality of what is left with a deterministic Miller-Rabin
     witness set that is exact for every integer below 2**64;
  3. split stubborn composites with Pollard's rho in Brent's variant,
     batching 128 sequence differences into a single gcd.

Input is either the batch file the grader drops in /input (answer goes
to the matching file in /output) or, when no such file exists, stdin
with the answer on stdout.  Format either way: first integer N, then N
integers; one line of space-separated prime factors per input, in
non-decreasing order.
"""

import os
import sys
from math import gcd, isqrt


def _primes_below(limit):
    """Odd primes below limit, by a plain sieve."""
    sieve = bytearray(b"\x01") * limit
    sieve[0:2] = b"\x00\x00"
    for i in range(2, isqrt(limit) + 1):
        if sieve[i]:
            step = i
            start = i * i
            sieve[start:limit:step] = b"\x00" * ((limit - 1 - start) // step + 1)
    return [i for i in range(3, limit, 2) if sieve[i]]


SMALL_PRIMES = _primes_below(1000)

# Witness set proven exact below 2**64 (Sinclair's seven bases).
WITNESSES = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)


def is_prime(n):
    """Deterministic Miller-Rabin for n < 2**64; n is odd and > 1 here."""
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    for a in WITNESSES:
        if a % n == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def brent_split(n):
    """Return a nontrivial divisor of composite n via Pollard-Brent.

    Deterministic: polynomials x**2 + c for c = 1, 2, 3, ... with a
    fixed starting value, so every run walks the same sequence.
    """
    # One Fermat probe: products of two neighbouring primes (like the
    # sample) fall out immediately instead of after a rho search.
    a = isqrt(n) + 1
    rest = a * a - n
    b = isqrt(rest)
    if b * b == rest:
        return a - b

    c = 1
    while True:
        y = 2
        block = 1
        found = None
        dead = False
        while block <= 1 << 20 and found is None and not dead:
            x = y
            for _ in range(block):
                y = (y * y + c) % n
            done = 0
            while done < block:
                batch = 128 if block - done > 128 else block - done
                mark = y
                product = 1
                # Four differences per modular reduction of the product:
                # the running product stays under ~250 bits, which the
                # C bigint code multiplies faster than four separate
                # reductions would run.
                steps = batch
                while steps >= 4:
                    y1 = (y * y + c) % n
                    y2 = (y1 * y1 + c) % n
                    y3 = (y2 * y2 + c) % n
                    y = (y3 * y3 + c) % n
                    product = product * (x - y1) * (x - y2) * (x - y3) * (x - y) % n
                    steps -= 4
                while steps:
                    y = (y * y + c) % n
                    product = product * (x - y) % n
                    steps -= 1
                g = gcd(product, n)
                if g == 1:
                    done += batch
                    continue
                if g < n:
                    found = g
                    break
                # The batch collided modulo n itself; replay it slowly
                # to isolate a single proper divisor.
                replay = mark
                for _ in range(batch):
                    replay = (replay * replay + c) % n
                    g = gcd(x - replay, n)
                    if 1 < g < n:
                        found = g
                        break
                dead = found is None  # unhelpful collision: next polynomial
                break
            block <<= 1
        if found is not None:
            return found
        c += 1


def factor_line(n):
    """Prime factors of n as one space-separated string, sorted."""
    if n < 2:
        return ""  # outside the spec (X >= 2); never reached on tests
    factors = []

    twos = (n & -n).bit_length() - 1
    if twos:
        factors.extend([2] * twos)
        n >>= twos

    for p in SMALL_PRIMES:
        if p * p > n:
            break
        while n % p == 0:
            factors.append(p)
            n //= p
        if n == 1:
            break

    # Whatever survives trial division is 1, prime, or a product of
    # primes >= 1000.  Work through it with an explicit stack.
    stack = [n] if n > 1 else []
    while stack:
        m = stack.pop()
        if m == 1:
            continue
        root = isqrt(m)
        if root * root == m:
            stack.append(root)
            stack.append(root)
        elif is_prime(m):
            factors.append(m)
        else:
            d = brent_split(m)
            stack.append(d)
            stack.append(m // d)

    factors.sort()
    return " ".join(map(str, factors))


def solve(data):
    numbers = list(map(int, data.split()))
    if not numbers:
        return b""
    count, values = numbers[0], numbers[1:1 + numbers[0]]
    cache = {}
    lines = []
    for value in values:
        line = cache.get(value)
        if line is None:
            line = cache[value] = factor_line(value)
        lines.append(line)
    return ("\n".join(lines) + "\n").encode()


def main():
    names = []
    if os.path.isdir("/input"):
        names = [name for name in os.listdir("/input") if name.endswith(".in")]
    if names:
        os.makedirs("/output", exist_ok=True)
        for name in sorted(names):
            with open("/input/" + name, "rb") as handle:
                answer = solve(handle.read())
            with open("/output/" + name[:-3] + ".out", "wb") as handle:
                handle.write(answer)
    else:
        sys.stdout.buffer.write(solve(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
