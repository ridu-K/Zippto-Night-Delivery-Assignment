# Zippto Night Owl: do night orders pay?

**No, not as run today.** Night orders lose Rs 21.52 each, against a gain of Rs 97.17 by day. Free delivery lifted night orders per user by 14.85%, but the lift faded to zero by week 8 and night margin per user fell 31%.

- **Dashboard:** https://zippto-night-delivery-assignment-bpahmfv6vjeflfo4t6jjq8.streamlit.app/
- **Report and CFO memo:** https://docs.google.com/document/d/1FMLB-AC5ypxoQQKsC7-3gCfDpN0tCUoqFCetkKsSlH0/edit?usp=sharing
- **12 answers with queries:** [outputs/answers.md](outputs/answers.md)

## Run it

The dashboard runs from the cleaned data in `data/processed/`:

```
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

To rebuild everything, unzip the dataset into `data/raw/`, then:

```
python src/build.py        # clean, check, answer the 12 questions
python src/experiment.py   # experiment, scenarios, forecast
python src/test_dashboard.py   # dashboard numbers must equal the SQL answers
```

## Files

- `sql/01_clean.sql`: raw rows to clean delivered orders
- `sql/02_questions.sql`: one query per question
- `sql/03_experiment.sql`: one row per assigned user
- `src/`: Python that runs the SQL and the experiment statistics
- `app/`: dashboard and the "Ask the data" box
