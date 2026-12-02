import pandas as pd

from app.db.session import SessionLocal
from app.services.ml_loader import ARTIFACTS_DIR
from app.services.segmentation_service import raw_segments, segment_names

df = pd.read_parquet(ARTIFACTS_DIR / "customer_segmentation" / "segments.parquet")
print("Noms :", segment_names())
sample = df.sample(300, random_state=0)
db = SessionLocal()
pred = raw_segments(db, [int(i) for i in sample.index])
ok = sum(pred.get(int(i)) == int(s) for i, s in sample["segment"].items())
print(f"Concordance avec segments.parquet : {ok}/{len(sample)} (prédits : {len(pred)})")