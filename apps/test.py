from mpmath import mp

# Set the precision
mp.dps = 10001 # 10000 digits plus the '3' before the decimal

# Calculate and print pi
pi_value = mp.pi
print(f"Pi to {mp.dps - 1} digits:")
print(pi_value)

