import csv
import math
from collections import Counter, defaultdict

# -----------------------------
# レアリティの順番（表示・計算の順序を固定）
# -----------------------------
RARITIES = ["コモン", "アンコモン", "レア", "レジェンダリー"]

# -----------------------------
# レアリティごとの重み（出やすさ）
# -----------------------------
RARITY_WEIGHT = {
    "コモン": 1.0,
    "アンコモン": 0.4,
    "レア": 0.1,
    "レジェンダリー": 0.025,
}

# -----------------------------
# 「運の差」を数で見たいので、レアリティを点数に変換
# （点数が高いほど強い、という仮定）
# -----------------------------
RARITY_POINTS = {
    "コモン": 0,
    "アンコモン": 1,
    "レア": 2,
    "レジェンダリー": 3,
}


# -----------------------------
# card.csv を読んで、レアリティ別の枚数を数える
# 形式例:
# 深淵儀式,コモン
# 弾幕,コモン
# ...
# -----------------------------
def load_rarity_counts(csv_path: str) -> Counter:
    counts = Counter()

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)

        for row_index, row in enumerate(reader, start=1):
            # 空行は無視
            if not row:
                continue

            # 前後の空白を消す
            row = [cell.strip() for cell in row]

            # 2列未満なら不正
            if len(row) < 2:
                raise ValueError(f"{csv_path} の {row_index}行目が不正です（例: カード名,コモン）: {row}")

            name = row[0]
            rarity = row[1]

            # 1行目がヘッダーっぽい場合はスキップ（任意対応）
            if row_index == 1:
                header_like = (
                    (name.lower() in ["name", "card", "cardname", "カード名"]) and
                    (rarity.lower() in ["rarity", "レアリティ"])
                )
                if header_like:
                    continue

            # レアリティが想定外ならエラー
            if rarity not in RARITY_WEIGHT:
                allowed = " / ".join(RARITY_WEIGHT.keys())
                raise ValueError(f"{csv_path} の {row_index}行目: レアリティ '{rarity}' は未対応です。対応: {allowed}")

            counts[rarity] += 1

    total_cards = sum(counts.values())
    if total_cards < 5:
        raise ValueError(f"カード総数が {total_cards}枚です。5枚提示するには最低5枚必要です。")

    # 存在しないレアリティも 0 で埋める（表示が安定する）
    for r in RARITIES:
        if r not in counts:
            counts[r] = 0

    return counts


# -----------------------------
# 1回の提示（5枚・重複なし）の「内訳確率」を厳密に計算
# ここは「引いたカードは戻さずに5回引く」をそのまま計算で再現します
# -----------------------------
def calc_offer_distribution(rarity_counts: Counter, offer_size: int = 5) -> dict:
    # 状態は「残っている枚数」
    # dp[(残コモン, 残アンコモン, 残レア, 残レジェ)] = その状態の確率
    start_state = tuple(rarity_counts[r] for r in RARITIES)
    dp = {start_state: 1.0}

    # 5回引く（提示の5枚を作る）
    for _ in range(offer_size):
        next_dp = defaultdict(float)

        for state, prob in dp.items():
            nc, nu, nr, nl = state

            # 合計重み（残枚数 × レアリティ重み）
            total_weight = (
                nc * RARITY_WEIGHT["コモン"] +
                nu * RARITY_WEIGHT["アンコモン"] +
                nr * RARITY_WEIGHT["レア"] +
                nl * RARITY_WEIGHT["レジェンダリー"]
            )
            if total_weight <= 0.0:
                continue

            # 次に引く1枚がコモン
            if nc > 0:
                p = (nc * RARITY_WEIGHT["コモン"]) / total_weight
                next_dp[(nc - 1, nu, nr, nl)] += prob * p

            # 次に引く1枚がアンコモン
            if nu > 0:
                p = (nu * RARITY_WEIGHT["アンコモン"]) / total_weight
                next_dp[(nc, nu - 1, nr, nl)] += prob * p

            # 次に引く1枚がレア
            if nr > 0:
                p = (nr * RARITY_WEIGHT["レア"]) / total_weight
                next_dp[(nc, nu, nr - 1, nl)] += prob * p

            # 次に引く1枚がレジェ
            if nl > 0:
                p = (nl * RARITY_WEIGHT["レジェンダリー"]) / total_weight
                next_dp[(nc, nu, nr, nl - 1)] += prob * p

        dp = dict(next_dp)

    # 引き終わった状態（残り枚数）から、引いた枚数（提示の内訳）へ変換
    start_nc, start_nu, start_nr, start_nl = start_state
    dist = defaultdict(float)

    for end_state, prob in dp.items():
        end_nc, end_nu, end_nr, end_nl = end_state

        c = start_nc - end_nc
        u = start_nu - end_nu
        r = start_nr - end_nr
        l = start_nl - end_nl

        dist[(c, u, r, l)] += prob

    return dict(dist)


# -----------------------------
# 5枚提示の「内訳確率」から、1提示あたりの期待枚数を計算
# -----------------------------
def calc_expected_offer_counts(offer_dist: dict) -> dict:
    expected = {r: 0.0 for r in RARITIES}

    for (c, u, rr, l), p in offer_dist.items():
        expected["コモン"] += c * p
        expected["アンコモン"] += u * p
        expected["レア"] += rr * p
        expected["レジェンダリー"] += l * p

    return expected


# -----------------------------
# 5枚提示の内訳から「最高レアを選ぶ」ルールで、
# 最終的に選ばれるレアリティの確率を作る
# -----------------------------
def calc_selected_rarity_pmf_highest(offer_dist: dict) -> dict:
    pmf = {r: 0.0 for r in RARITIES}

    for (c, u, r, l), p in offer_dist.items():
        if l > 0:
            pmf["レジェンダリー"] += p
        elif r > 0:
            pmf["レア"] += p
        elif u > 0:
            pmf["アンコモン"] += p
        else:
            pmf["コモン"] += p

    return pmf


# -----------------------------
# 「レアリティ確率」→「ポイント確率」に変換
# -----------------------------
def rarity_pmf_to_point_pmf(rarity_pmf: dict) -> dict:
    point_pmf = defaultdict(float)
    for rarity, p in rarity_pmf.items():
        point = RARITY_POINTS[rarity]
        point_pmf[point] += p
    return dict(point_pmf)


# -----------------------------
# 確率分布の足し算（たたみ込み）
# -----------------------------
def convolve_pmf(pmf_a: dict, pmf_b: dict) -> dict:
    out = defaultdict(float)
    for va, pa in pmf_a.items():
        for vb, pb in pmf_b.items():
            out[va + vb] += pa * pb
    return dict(out)


# -----------------------------
# 「同じ分布を n 回足した分布」を作る
# -----------------------------
def sum_n_times(pmf_one: dict, n: int) -> dict:
    pmf = {0: 1.0}
    for _ in range(n):
        pmf = convolve_pmf(pmf, pmf_one)
    return pmf


# -----------------------------
# 分布から平均と標準偏差（ブレ）を計算
# -----------------------------
def mean_and_std(pmf: dict) -> tuple[float, float]:
    mean = 0.0
    for v, p in pmf.items():
        mean += v * p

    var = 0.0
    for v, p in pmf.items():
        var += (v - mean) ** 2 * p

    return mean, math.sqrt(var)


# -----------------------------
# 2チームの差（A - B）の分布を作る
# -----------------------------
def diff_pmf(pmf_team: dict) -> dict:
    out = defaultdict(float)
    for a, pa in pmf_team.items():
        for b, pb in pmf_team.items():
            out[a - b] += pa * pb
    return dict(out)


# -----------------------------
# |差| >= k の確率を求める
# -----------------------------
def prob_abs_diff_at_least(diff_distribution: dict, k: int) -> float:
    s = 0.0
    for d, p in diff_distribution.items():
        if abs(d) >= k:
            s += p
    return s


# -----------------------------
# 「特定レアリティの “狙った1枚” が、5枚提示に1回でも出る確率」を計算
# ポイント:
# - カード名は指定しない
# - そのレアリティの中の「特定の1枚」を狙う
# - 5枚提示の中で同じカードは重複しない（当然）
# - 5枚提示ごとにカード群は元に戻るので、提示は独立とみなせる
# -----------------------------
def prob_target_specific_card_appears_in_one_offer(rarity_counts: Counter, target_rarity: str, offer_size: int = 5) -> float:
    # そのレアリティのカードが0枚なら、狙いようがないので確率0
    if rarity_counts[target_rarity] <= 0:
        return 0.0

    # 狙ったカードを「1枚」だけ特別扱いする
    # 例: コモン16枚なら、狙い1枚 + その他コモン15枚
    start_target = 1
    start_other_of_target = rarity_counts[target_rarity] - 1

    # レアリティ別の残枚数（狙いのレアリティだけは「狙い以外」に置き換える）
    def get_start_counts_except_target():
        counts = {}
        for r in RARITIES:
            if r == target_rarity:
                counts[r] = start_other_of_target
            else:
                counts[r] = rarity_counts[r]
        return counts

    start_counts = get_start_counts_except_target()

    # dp[(残狙い, 残コモン他, 残アンコモン, 残レア, 残レジェ)] = その状態の確率
    # ※ target_rarity の「狙い以外」は start_counts に入っている
    # ※ 狙いカードは start_target (=1) として別に持つ
    start_state = (
        start_target,
        start_counts["コモン"],
        start_counts["アンコモン"],
        start_counts["レア"],
        start_counts["レジェンダリー"],
    )
    dp = {start_state: 1.0}

    # 「狙いカードが1度も出ない確率」を最後に求めたいので、
    # dp は狙いが残っている状態だけ追跡します（狙いが引かれたらその経路は除外）
    for _ in range(offer_size):
        next_dp = defaultdict(float)

        for state, prob in dp.items():
            t, nc, nu, nr, nl = state  # t=狙いカードの残り（0か1）

            # 合計重みを作る（狙いカードも候補に入れる）
            total_weight = 0.0

            # 狙いカード（1枚）
            if t > 0:
                total_weight += 1 * RARITY_WEIGHT[target_rarity]

            # それ以外のカード
            total_weight += nc * RARITY_WEIGHT["コモン"]
            total_weight += nu * RARITY_WEIGHT["アンコモン"]
            total_weight += nr * RARITY_WEIGHT["レア"]
            total_weight += nl * RARITY_WEIGHT["レジェンダリー"]

            if total_weight <= 0.0:
                continue

            # ここが重要:
            # 狙いカードを引く遷移は「狙いが出た」ので、"狙いが出ない確率" を求めるために next_dp に入れません。
            # （狙いが出ない経路だけを残す）
            if t > 0:
                p_target = (1 * RARITY_WEIGHT[target_rarity]) / total_weight
                # 狙いが出た経路は捨てる（next_dp に加えない）

            # コモン（狙いレアリティがコモンの場合も、ここは「狙い以外のコモン枚数」なのでOK）
            if nc > 0:
                p = (nc * RARITY_WEIGHT["コモン"]) / total_weight
                next_dp[(t, nc - 1, nu, nr, nl)] += prob * p

            # アンコモン
            if nu > 0:
                p = (nu * RARITY_WEIGHT["アンコモン"]) / total_weight
                next_dp[(t, nc, nu - 1, nr, nl)] += prob * p

            # レア
            if nr > 0:
                p = (nr * RARITY_WEIGHT["レア"]) / total_weight
                next_dp[(t, nc, nu, nr - 1, nl)] += prob * p

            # レジェンダリー
            if nl > 0:
                p = (nl * RARITY_WEIGHT["レジェンダリー"]) / total_weight
                next_dp[(t, nc, nu, nr, nl - 1)] += prob * p

        dp = dict(next_dp)

    # dp は「狙いが一度も出なかった経路」だけの確率が残っている
    prob_no_target = sum(dp.values())
    prob_yes_target = 1.0 - prob_no_target

    # 念のため、丸め誤差対策
    if prob_yes_target < 0.0:
        prob_yes_target = 0.0
    if prob_yes_target > 1.0:
        prob_yes_target = 1.0

    return prob_yes_target


# -----------------------------
# 「N枚（提示の総枚数）見たときに、狙った1枚が1回でも出る確率」を出す
# N は 5,10,15,20,25 のように「5の倍数」前提
# 提示1回（5枚）ごとにカード群は戻るので、提示は独立として計算できる
# -----------------------------
def prob_target_specific_card_appears_in_total_shown(rarity_counts: Counter, target_rarity: str, total_shown_cards: int) -> float:
    if total_shown_cards % 5 != 0:
        raise ValueError("total_shown_cards は 5 の倍数で指定してください（例: 5,10,15,20,25）")

    offers = total_shown_cards // 5
    p_in_one = prob_target_specific_card_appears_in_one_offer(rarity_counts, target_rarity, offer_size=5)

    # 1回も出ない確率 = (1 - p)^offers
    p_at_least_once = 1.0 - ((1.0 - p_in_one) ** offers)

    # 丸め誤差対策
    if p_at_least_once < 0.0:
        p_at_least_once = 0.0
    if p_at_least_once > 1.0:
        p_at_least_once = 1.0

    return p_at_least_once


# -----------------------------
# ここから実行
# -----------------------------
if __name__ == "__main__":
    csv_path = "card.csv"

    # 1) CSVからレアリティ別の枚数を集計
    rarity_counts = load_rarity_counts(csv_path)

    print("=== CSVから集計した枚数 ===")
    for r in RARITIES:
        print(f"{r}: {rarity_counts[r]}枚")

    # 2) 1提示（5枚）の内訳確率を計算
    offer_dist = calc_offer_distribution(rarity_counts, offer_size=5)

    total_offer_prob = sum(offer_dist.values())
    print("")
    print("=== 内訳確率の合計（1.0に近いほどOK） ===")
    print(f"{total_offer_prob:.12f}")

    # 3) 1提示（5枚）のレアリティ別「期待枚数」を計算して表示
    expected_offer = calc_expected_offer_counts(offer_dist)

    print("")
    print("=== 1提示（5枚）のレアリティ別 期待枚数 ===")
    for r in ["コモン", "アンコモン", "レア", "レジェンダリー"]:
        print(f"{r}: {expected_offer[r]:.6f} 枚 / 5枚")

    print("")
    print("=== 1セット（提示5回=合計25枚）のレアリティ別 期待枚数 ===")
    for r in ["コモン", "アンコモン", "レア", "レジェンダリー"]:
        print(f"{r}: {expected_offer[r] * 5:.6f} 枚 / 25枚")

    # 4) 最高レアを選ぶ場合の「最終的に選ばれるレアリティ確率」
    selected_rarity_pmf = calc_selected_rarity_pmf_highest(offer_dist)

    print("")
    print("=== 1回の選択で、最終的に選ばれるレアリティ（% と期待枚数［1人5回］） ===")

    picks_player = 5  # 1人が選ぶ回数

    for r in ["コモン", "アンコモン", "レア", "レジェンダリー"]:
        p = selected_rarity_pmf[r]
        print(f"{r}: {p * 100:.2f}%")
        print(f"  期待枚数（1人5回）: {p * picks_player:.6f} 枚")

    # 5) 1回の選択を「ポイント分布」に変換（コモン0、アンコモン1、レア2、レジェ3）
    point_pmf_one_pick = rarity_pmf_to_point_pmf(selected_rarity_pmf)

    # 6) 1人（5回）の合計ポイント分布
    pmf_player = sum_n_times(point_pmf_one_pick, 5)
    mean_player, std_player = mean_and_std(pmf_player)

    print("")
    print("=== 1人（5回選択）の合計ポイント ===")
    print(f"平均: {mean_player:.6f}")
    print(f"標準偏差（ブレの大きさ）: {std_player:.6f}")

    # 7) 1チーム（2人=10回）の合計ポイント分布
    pmf_team = sum_n_times(point_pmf_one_pick, 10)
    mean_team, std_team = mean_and_std(pmf_team)

    print("")
    print("=== 1チーム（2人=10回選択）の合計ポイント ===")
    print(f"平均: {mean_team:.6f}")
    print(f"標準偏差（ブレの大きさ）: {std_team:.6f}")

    # 8) 2チームの差（A-B）の分布
    pmf_diff = diff_pmf(pmf_team)
    mean_diff, std_diff = mean_and_std(pmf_diff)

    print("")
    print("=== 2チームの差（A-B） ===")
    print(f"平均（ほぼ0になるはず）: {mean_diff:.12f}")
    print(f"標準偏差（運の差の典型的な大きさ）: {std_diff:.6f}")

    # 9) |差| が一定以上になる確率（% 表記）
    print("")
    print("=== |差| が一定以上になる確率 ===")
    for k in [1, 2, 3, 4, 5]:
        p = prob_abs_diff_at_least(pmf_diff, k)
        print(f"|差| >= {k}: {p * 100:.2f}%")

    # 10) 「特定レアリティの狙った1枚が、見た選択肢の中に1回でも出る確率」
    print("")
    print("=== 狙った1枚が“見た選択肢”に1回でも出る確率（カード名ではなくレアリティ内の特定1枚） ===")
    totals = [5, 10, 15, 20, 25]

    for target_rarity in ["コモン", "アンコモン", "レア", "レジェンダリー"]:
        n = rarity_counts[target_rarity]
        if n <= 0:
            print(f"{target_rarity}: そのレアリティのカードが0枚なので計算できません")
            continue

        # 参考として「提示1回（5枚）だけ」の確率も出す
        p_one_offer = prob_target_specific_card_appears_in_one_offer(rarity_counts, target_rarity, offer_size=5)

        print(f"{target_rarity}（全{n}枚の中の狙った1枚）:")
        print(f"  5枚提示1回で出る確率: {p_one_offer * 100:.2f}%")

        for total_shown in totals:
            p_total = prob_target_specific_card_appears_in_total_shown(rarity_counts, target_rarity, total_shown_cards=total_shown)
            print(f"  {total_shown:2d}枚 見たとき（提示{total_shown // 5}回）: {p_total * 100:.2f}%")
