"""Local logistic regression. Only information available at entry is used."""
from datetime import datetime
import numpy as np


def features(t):
    dt = datetime.fromisoformat(t["opened"])
    return ("intercept", "symbol:"+t["asset"], "side:"+t["trade_type"],
            "weekday:"+str(dt.weekday()), "hour:"+str(dt.hour//4))


def evaluate(rows):
    trades = sorted((t for t in rows if t.get("opened") and t["trade_type"] in ("Buy","Sell")),
                    key=lambda t:t["opened"])
    report = dict(samples=len(trades), message="Collecting history · 150 closed MT5 trades required")
    if len(trades) < 150:
        return report
    cut = int(len(trades)*.8)
    cutoff = trades[cut]["opened"]
    train = [t for t in trades[:cut] if t["date"] < cutoff]
    test = trades[cut:]
    if len(train)<100 or len({t["profit_loss"]>0 for t in train})<2:
        report.update(message="Waiting for more non-overlapping trades with both outcomes")
        return report
    vocabulary = sorted({k for t in train for k in features(t)})
    index = {k:i for i,k in enumerate(vocabulary)}
    def encode(data):
        x = np.zeros((len(data),len(index)))
        for i,t in enumerate(data):
            for k in features(t):
                if k in index:
                    x[i,index[k]]=1
        return x,np.array([float(t["profit_loss"]>0) for t in data])
    x,y = encode(train)
    z,actual = encode(test)
    weights = np.zeros(x.shape[1])
    def sigmoid(v):
        return 1/(1+np.exp(-v))
    for _ in range(150):
        gradient = x.T @ (sigmoid(x @ weights)-y)/len(y)
        gradient[1:] += .025*weights[1:]
        weights -= .6*gradient
    probabilities = sigmoid(z @ weights)
    accuracy = np.mean((probabilities>=.5)==actual)
    baseline = np.mean((y.mean()>=.5)==actual)
    brier = np.mean((probabilities-actual)**2)
    better = accuracy>baseline and brier<np.mean((y.mean()-actual)**2)
    report.update(train=len(train),test=len(test),accuracy=round(float(accuracy)*100,1),
                  baseline=round(float(baseline)*100,1),brier=round(float(brier),3),
                  message="Outperformed baseline on this sample" if better else "No clear improvement over baseline")
    report["baselineBrier"] = round(float(np.mean((y.mean()-actual)**2)),3)
    report["buckets"] = []
    for lower,upper in [(0,.4),(.4,.6),(.6,1.01)]:
        mask = (probabilities>=lower) & (probabilities<upper)
        if mask.any():
            report["buckets"].append(dict(size=int(mask.sum()),
                estimate=round(float(probabilities[mask].mean())*100,1),
                observed=round(float(actual[mask].mean())*100,1)))
    return report
