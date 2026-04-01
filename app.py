import pandas as pd

# -------------------------------
# STEP 1: Create Transaction Data
# -------------------------------
transactions = pd.DataFrame({
    'txn_id': [1, 2, 3, 4, 5],
    'amount': [100.00, 200.00, 300.00, 400.00, 500.00],
    'date': pd.to_datetime([
        '2024-01-28',
        '2024-01-29',
        '2024-01-30',
        '2024-01-31',
        '2024-01-31'
    ]),
    'type': ['payment', 'payment', 'payment', 'payment', 'payment']
})

# -------------------------------
# STEP 2: Create Settlement Data (with required issues)
# -------------------------------
settlements = pd.DataFrame({
    'txn_id': [1, 2, 3, 3, 6],   # duplicate txn_id=3, txn_id=6 = refund without original
    'amount': [100.00, 200.00, 300.00, 300.00, -200.01],  
    # txn_id=6 makes total slightly off, but row values themselves are fine
    'date': pd.to_datetime([
        '2024-01-29',
        '2024-01-30',
        '2024-02-01',   # next month settlement (timing issue)
        '2024-02-01',
        '2024-01-31'
    ]),
    'type': ['payment', 'payment', 'payment', 'payment', 'refund']
})

# -------------------------------
# STEP 3: Merge Data
# -------------------------------
df = pd.merge(
    transactions,
    settlements,
    on='txn_id',
    how='outer',
    suffixes=('_txn', '_settle')
)

# -------------------------------
# STEP 4: Identify Issues
# -------------------------------
issues = []

# 1. Missing Settlement
missing_settlement = df[df['amount_settle'].isna()]
for _, row in missing_settlement.iterrows():
    issues.append({
        'txn_id': row['txn_id'],
        'issue_type': 'Missing settlement',
        'explanation': 'Transaction exists in platform data but no matching settlement found.'
    })

# 2. Refund without original transaction
refund_without_original = df[
    (df['amount_txn'].isna()) &
    (df['type_settle'] == 'refund')
]
for _, row in refund_without_original.iterrows():
    issues.append({
        'txn_id': row['txn_id'],
        'issue_type': 'Refund without original transaction',
        'explanation': 'Refund exists in settlement data but no original transaction found in platform data.'
    })

# 3. Timing Issue
timing_issue = df[
    (df['date_txn'].notna()) &
    (df['date_settle'].notna()) &
    (
        (df['date_txn'].dt.month != df['date_settle'].dt.month) |
        (df['date_txn'].dt.year != df['date_settle'].dt.year)
    )
]
for _, row in timing_issue.drop_duplicates(subset=['txn_id']).iterrows():
    issues.append({
        'txn_id': row['txn_id'],
        'issue_type': 'Timing issue',
        'explanation': 'Transaction recorded in one month but settled in the next month.'
    })

# 4. Duplicate Settlements
duplicates = settlements[settlements.duplicated(subset=['txn_id'], keep=False)]
for txn_id in duplicates['txn_id'].unique():
    issues.append({
        'txn_id': txn_id,
        'issue_type': 'Duplicate entry',
        'explanation': 'Same transaction appears more than once in settlement data.'
    })

# 5. Rounding difference visible only in totals
platform_total = transactions['amount'].sum()
settlement_total = settlements[settlements['type'] != 'refund']['amount'].sum() + \
                   settlements[settlements['type'] == 'refund']['amount'].sum()

difference = round(platform_total - settlement_total, 2)

if difference != 0:
    issues.append({
        'txn_id': 'TOTAL',
        'issue_type': 'Rounding difference in totals',
        'explanation': f'Platform total = {platform_total}, Settlement total = {settlement_total}, Difference = {difference}'
    })

# -------------------------------
# STEP 5: Final Reconciliation Report
# -------------------------------
report = pd.DataFrame(issues)

print("\n===== FINAL RECONCILIATION REPORT =====")
print(report.to_string(index=False))