"""
Arbitrage and Matched Betting Calculator
----------------------------------------
Two modes:
  1. Arb finder     - checks whether a set of odds guarantees a profit
                      and splits your stake across the outcomes.
  2. Matched betting - works out the lay stake, liability and locked-in
                      result for qualifying bets and free bets.

Odds can be typed as decimal (2.5) or fractional (3/2).
Results can be logged to a CSV file to track running profit.

Run:  python betting_calculator.py
"""

import csv
import os
from datetime import date
from fractions import Fraction

LOG_FILE = "betting_log.csv"


# ---------- helpers ----------

def parse_odds(text):
    """Convert '5/2' or '3.5' to decimal odds (float)."""
    text = text.strip()
    if "/" in text:
        frac = Fraction(text)
        odds = float(frac) + 1
    else:
        odds = float(text)
    if odds <= 1:
        raise ValueError("Odds must be greater than 1.0 (or a positive fraction).")
    return odds


def ask_odds(prompt):
    while True:
        try:
            return parse_odds(input(prompt))
        except (ValueError, ZeroDivisionError) as err:
            print(f"  Invalid odds: {err}")


def ask_number(prompt, minimum=0.0, default=None):
    while True:
        raw = input(prompt).strip()
        if raw == "" and default is not None:
            return default
        try:
            value = float(raw)
            if value < minimum:
                raise ValueError
            return value
        except ValueError:
            print(f"  Please enter a number of at least {minimum}.")


def euro(amount):
    sign = "-" if amount < 0 else ""
    return f"{sign}€{abs(amount):,.2f}"


# ---------- core maths ----------

def arb_check(odds_list, total_stake):
    """Return the arb maths for any number of outcomes."""
    implied = [1 / o for o in odds_list]
    book = sum(implied)
    stakes = [total_stake * p / book for p in implied]
    payout = total_stake / book
    profit = payout - total_stake
    return {
        "book_percent": book * 100,
        "is_arb": book < 1,
        "stakes": stakes,
        "payout": payout,
        "profit": profit,
        "roi_percent": profit / total_stake * 100,
    }


def matched_bet(back_stake, back_odds, lay_odds, commission, bet_type):
    """
    bet_type:
      'qualifying' - your own cash, stake returned if it wins
      'free'       - free bet, stake NOT returned (SNR)
    """
    if bet_type == "qualifying":
        lay_stake = back_stake * back_odds / (lay_odds - commission)
        back_win_gain = back_stake * (back_odds - 1)
        back_lose_cost = back_stake
    elif bet_type == "free":
        lay_stake = back_stake * (back_odds - 1) / (lay_odds - commission)
        back_win_gain = back_stake * (back_odds - 1)
        back_lose_cost = 0.0
    else:
        raise ValueError("bet_type must be 'qualifying' or 'free'")

    liability = lay_stake * (lay_odds - 1)
    if_back_wins = back_win_gain - liability
    if_lay_wins = lay_stake * (1 - commission) - back_lose_cost

    result = {
        "lay_stake": lay_stake,
        "liability": liability,
        "if_back_wins": if_back_wins,
        "if_lay_wins": if_lay_wins,
    }
    if bet_type == "free":
        result["retention_percent"] = min(if_back_wins, if_lay_wins) / back_stake * 100
    return result


# ---------- logging ----------

def log_result(mode, description, profit):
    new_file = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["date", "mode", "description", "profit"])
        writer.writerow([date.today().isoformat(), mode, description, f"{profit:.2f}"])
    print(f"  Logged to {LOG_FILE}")


def show_log():
    if not os.path.exists(LOG_FILE):
        print("\nNo results logged yet.")
        return
    total = 0.0
    print(f"\n{'Date':<12}{'Mode':<10}{'Description':<30}{'Profit':>10}")
    print("-" * 62)
    with open(LOG_FILE, newline="") as f:
        for row in csv.DictReader(f):
            profit = float(row["profit"])
            total += profit
            print(f"{row['date']:<12}{row['mode']:<10}{row['description'][:29]:<30}{euro(profit):>10}")
    print("-" * 62)
    print(f"{'Running total':<52}{euro(total):>10}")


def maybe_log(mode, profit):
    if input("\nLog this result? (y/n): ").strip().lower() == "y":
        desc = input("  Short description (e.g. 'Paddy Power €10 free bet'): ").strip() or mode
        log_result(mode, desc, profit)


# ---------- menus ----------

def arb_menu():
    print("\n--- Arb finder ---")
    n = int(ask_number("How many outcomes? (2 for tennis, 3 for football 1X2): ", minimum=2))
    odds = [ask_odds(f"  Best odds for outcome {i + 1}: ") for i in range(n)]
    total = ask_number("Total amount to stake (€): ", minimum=0.01)

    r = arb_check(odds, total)
    print(f"\nCombined book: {r['book_percent']:.2f}%")
    if not r["is_arb"]:
        print("No arb. The book is over 100%, so you'd lose "
              f"{euro(-r['profit'])} whatever happens.")
        return

    print("ARB FOUND\n")
    for i, (o, s) in enumerate(zip(odds, r["stakes"]), start=1):
        print(f"  Outcome {i}: stake {euro(s)} at {o:.2f}  ->  returns {euro(s * o)}")
    print(f"\nGuaranteed return: {euro(r['payout'])}")
    print(f"Guaranteed profit: {euro(r['profit'])} ({r['roi_percent']:.2f}%)")
    print("Tip: round stakes to whole euro to look less like an arber, "
          "then re-check the profit.")
    maybe_log("arb", r["profit"])


def matched_menu():
    print("\n--- Matched betting ---")
    print("  1. Qualifying bet (your own money)")
    print("  2. Free bet (stake not returned)")
    choice = input("Choose 1 or 2: ").strip()
    bet_type = "free" if choice == "2" else "qualifying"

    stake = ask_number("Bookie stake / free bet value (€): ", minimum=0.01)
    back = ask_odds("Bookie back odds: ")
    lay = ask_odds("Exchange lay odds: ")
    comm_pct = ask_number("Exchange commission % [default 5]: ", minimum=0, default=5)
    commission = comm_pct / 100

    r = matched_bet(stake, back, lay, commission, bet_type)
    print(f"\nLay stake:  {euro(r['lay_stake'])}")
    print(f"Liability:  {euro(r['liability'])}  (needed in your exchange account)")
    print(f"If the bookie bet wins: {euro(r['if_back_wins'])}")
    print(f"If the lay bet wins:    {euro(r['if_lay_wins'])}")
    if bet_type == "free":
        print(f"Free bet retention:     {r['retention_percent']:.1f}%")

    balance = ask_number("\nYour exchange balance (€) [Enter to skip]: ", minimum=0, default=-1)
    if balance >= 0 and balance < r["liability"]:
        print(f"WARNING: you need {euro(r['liability'] - balance)} more in your "
              "exchange account to cover the liability.")

    maybe_log(bet_type, min(r["if_back_wins"], r["if_lay_wins"]))


def main():
    print("=" * 40)
    print(" Arb & Matched Betting Calculator")
    print("=" * 40)
    while True:
        print("\n1. Arb finder\n2. Matched betting\n3. View profit log\n4. Quit")
        choice = input("Choose: ").strip()
        if choice == "1":
            arb_menu()
        elif choice == "2":
            matched_menu()
        elif choice == "3":
            show_log()
        elif choice == "4":
            print("Bye. Gamble responsibly.")
            break
        else:
            print("Please choose 1-4.")


if __name__ == "__main__":
    main()
