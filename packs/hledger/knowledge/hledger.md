# hledger

- The books are one text file, for example `books.journal`:

```
2026-01-05 Office rent
    expenses:rent          800.00 GBP
    assets:bank

2026-01-09 Invoice 12 paid
    assets:bank           1500.00 GBP
    income:sales
```

- Balance sheet: `hledger -f books.journal bs`. Income statement: `hledger -f books.journal is`.
- Every line of one account: `hledger -f books.journal register assets:bank`.
- A bank's CSV file can be read with a rules file: `hledger -f bank.csv print`.
