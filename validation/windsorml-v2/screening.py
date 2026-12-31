"""Colab CLI standalone replay. Embedded benchmark and reference are verbatim."""
"""Independent tabular baseline, not a reproduction of the old pipeline."""
import hashlib, json, platform, time, urllib.request, io
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
REV = "ba7e66955650b2ff0482517f256d84c1eda815e7"
BASE = f"https://huggingface.co/datasets/neashton/windsorml/resolve/{REV}/"
def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return r.read()
def digest(x):
    return hashlib.sha256(x).hexdigest()
geo_bytes, force_bytes, manifest_bytes, release_bytes = [
    fetch(p) for p in ("geo_parameters_all.csv","force_mom_all.csv","splits/v2/manifest.json","splits/v2/release.json")
]
manifest, release = json.loads(manifest_bytes), json.loads(release_bytes)
assert release["version"] == 2 and digest(manifest_bytes) == release["manifest_sha256"]
geo, force = [pd.read_csv(io.BytesIO(b)) for b in (geo_bytes, force_bytes)]
geo.columns, force.columns = geo.columns.str.strip(), force.columns.str.strip()
features = [c for c in geo.columns if c != "run"]
assert len(features) == 7 and set(geo.run) == set(force.run)
data = geo.merge(force, on="run", validate="one_to_one").set_index("run")
assert len(data) == 355
assert data[features+["cd","cl"]].notna().all().all()
assert np.isfinite(data[features+["cd","cl"]].to_numpy()).all()
eligible={int(str(x).removeprefix("run_")) for x in release["eligible_run_ids"]}
assert len(eligible)==344
def metrics(y,p):
    return {"rmse":float(np.sqrt(mean_squared_error(y,p))), "mae":float(mean_absolute_error(y,p)), "r2":float(r2_score(y,p))}
def model(name, hyperparameter):
    if name=="mean": return DummyRegressor(strategy="mean")
    if name=="ridge": return make_pipeline(StandardScaler(), Ridge(alpha=hyperparameter))
    return GradientBoostingRegressor(n_estimators=100,max_depth=hyperparameter,learning_rate=0.05,random_state=42)
result={"dataset_revision":REV,"source_bytes_sha256":{"geo":digest(geo_bytes),"force":digest(force_bytes),"manifest":digest(manifest_bytes)},"runtime":{"python":platform.python_version(),"sklearn":sklearn.__version__,"numpy":np.__version__,"pandas":pd.__version__,"platform":platform.platform()},"features":features,"splits":{}}
for family in ("full","geometry"):
    ids={key:[int(x.removeprefix("run_")) for x in manifest[f"{family}_{key}"]] for key in ("train","val","test")}
    assert set.union(*map(set,ids.values()))==eligible
    assert sum(map(len,ids.values()))==len(eligible)
    assert {k:len(v) for k,v in ids.items()}==release["split_counts"][family]
    parts={k:data.loc[v] for k,v in ids.items()}
    X={k:v[features] for k,v in parts.items()}
    out={"counts":{k:len(v) for k,v in ids.items()},"targets":{}}
    for target in ("cd","cl"):
        y={k:v[target] for k,v in parts.items()}
        candidates={}
        for name, grid in (("mean",[None]),("ridge",[0.01,0.1,1,10,100]),("gradient_boosting",[1,2,3])):
            vals=[]
            for hp in grid:
                m=model(name,hp).fit(X["train"],y["train"])
                vals.append((metrics(y["val"],m.predict(X["val"]))["rmse"],hp))
            _,best=min(vals,key=lambda x:x[0])
            fitted=model(name,best).fit(X["train"],y["train"])
            candidates[name]={"hyperparameter":best,"validation":metrics(y["val"],fitted.predict(X["val"]))}
        winner=min(candidates,key=lambda k:candidates[k]["validation"]["rmse"])
        # Refit on train+validation once; held-out predictions not used in selection.
        Xfinal=pd.concat([X["train"],X["val"]]); yfinal=pd.concat([y["train"],y["val"]])
        for name,c in candidates.items():
            m=model(name,c["hyperparameter"]).fit(Xfinal,yfinal)
            c["test"]=metrics(y["test"],m.predict(X["test"]))
        out["targets"][target]={"selected_by_validation":winner,"models":candidates}
    result["splits"][family]=out
print("BENCHMARK_JSON_START")
print(json.dumps(result,indent=2,allow_nan=False))
print("BENCHMARK_JSON_END")
reference = json.loads(r"""
{
  "dataset_revision": "ba7e66955650b2ff0482517f256d84c1eda815e7",
  "source_bytes_sha256": {
    "geo": "c0b224cd872fab96c7100c3d3731ed5c5e9996aaef7792352995dbe63cf9edf8",
    "force": "521b290f3df7f38b3e475f83c330e7511dfdd288b8544b5711d225fe07cb0d9d",
    "manifest": "0dc6f1801a9a3e7ee5a26c5ac5c465333495f1455525db1cc2caefcbfd0cfb02"
  },
  "runtime": {
    "python": "3.13.18",
    "sklearn": "1.6.1",
    "numpy": "2.4.6",
    "pandas": "2.2.3",
    "platform": "Linux-6.6.159+-x86_64-with-glibc2.39"
  },
  "features": [
    "ratio_length_back_fast",
    "ratio_height_nose_windshield",
    "ratio_height_fast_back",
    "side_taper",
    "clearance",
    "bottom_taper_angle",
    "frontal_area"
  ],
  "splits": {
    "full": {
      "counts": {
        "train": 276,
        "val": 33,
        "test": 35
      },
      "targets": {
        "cd": {
          "selected_by_validation": "ridge",
          "models": {
            "mean": {
              "hyperparameter": null,
              "validation": {
                "rmse": 0.026450109867583053,
                "mae": 0.020847992938704967,
                "r2": -0.02848673951410885
              },
              "test": {
                "rmse": 0.03405815333349766,
                "mae": 0.025381120859981905,
                "r2": -0.07632904876365187
              }
            },
            "ridge": {
              "hyperparameter": 100,
              "validation": {
                "rmse": 0.023435227762906123,
                "mae": 0.01835735463534436,
                "r2": 0.19261236612944
              },
              "test": {
                "rmse": 0.02768616067075755,
                "mae": 0.021240650892302364,
                "r2": 0.2887400768359055
              }
            },
            "gradient_boosting": {
              "hyperparameter": 3,
              "validation": {
                "rmse": 0.023920639867327568,
                "mae": 0.020106815273974916,
                "r2": 0.1588192581704344
              },
              "test": {
                "rmse": 0.024828055715822136,
                "mae": 0.01960433700033461,
                "r2": 0.4280101907815339
              }
            }
          }
        },
        "cl": {
          "selected_by_validation": "gradient_boosting",
          "models": {
            "mean": {
              "hyperparameter": null,
              "validation": {
                "rmse": 0.32625805040209377,
                "mae": 0.2766923558529753,
                "r2": -0.018423598355938653
              },
              "test": {
                "rmse": 0.3125775788843648,
                "mae": 0.2493872315611773,
                "r2": -0.015869584598637854
              }
            },
            "ridge": {
              "hyperparameter": 0.01,
              "validation": {
                "rmse": 0.281216727775121,
                "mae": 0.22696162849023843,
                "r2": 0.2433617683908168
              },
              "test": {
                "rmse": 0.27264311520602813,
                "mae": 0.23302854592677238,
                "r2": 0.2271212220853378
              }
            },
            "gradient_boosting": {
              "hyperparameter": 2,
              "validation": {
                "rmse": 0.2624001441897668,
                "mae": 0.21042965828292132,
                "r2": 0.3412295359635167
              },
              "test": {
                "rmse": 0.25235867205114626,
                "mae": 0.20298517643222216,
                "r2": 0.3378463481978189
              }
            }
          }
        }
      }
    },
    "geometry": {
      "counts": {
        "train": 239,
        "val": 34,
        "test": 71
      },
      "targets": {
        "cd": {
          "selected_by_validation": "ridge",
          "models": {
            "mean": {
              "hyperparameter": null,
              "validation": {
                "rmse": 0.02593090436580112,
                "mae": 0.021642691206233765,
                "r2": -0.07793014085973815
              },
              "test": {
                "rmse": 0.045375663920563365,
                "mae": 0.03262993628345545,
                "r2": -0.12041007888327293
              }
            },
            "ridge": {
              "hyperparameter": 10,
              "validation": {
                "rmse": 0.019690050547633252,
                "mae": 0.015540321742312943,
                "r2": 0.3784888120434845
              },
              "test": {
                "rmse": 0.037534941959834534,
                "mae": 0.02645829281907239,
                "r2": 0.23334050418403518
              }
            },
            "gradient_boosting": {
              "hyperparameter": 1,
              "validation": {
                "rmse": 0.02474187442993491,
                "mae": 0.019844244852887338,
                "r2": 0.01865777574187999
              },
              "test": {
                "rmse": 0.03816860180366733,
                "mae": 0.026720761201020786,
                "r2": 0.20723672316101138
              }
            }
          }
        },
        "cl": {
          "selected_by_validation": "gradient_boosting",
          "models": {
            "mean": {
              "hyperparameter": null,
              "validation": {
                "rmse": 0.25867745204855813,
                "mae": 0.1989518026572386,
                "r2": -0.0009932465782154232
              },
              "test": {
                "rmse": 0.4180954227275794,
                "mae": 0.32468330220850744,
                "r2": -0.2381353015874732
              }
            },
            "ridge": {
              "hyperparameter": 0.01,
              "validation": {
                "rmse": 0.20880073068529234,
                "mae": 0.1663645753440642,
                "r2": 0.34780415662145414
              },
              "test": {
                "rmse": 0.3687336086670985,
                "mae": 0.30977610205114636,
                "r2": 0.036963543883545724
              }
            },
            "gradient_boosting": {
              "hyperparameter": 3,
              "validation": {
                "rmse": 0.1727415823505666,
                "mae": 0.13102418480720093,
                "r2": 0.5536168573728828
              },
              "test": {
                "rmse": 0.3703574498209449,
                "mae": 0.28151207111287524,
                "r2": 0.028462763969529292
              }
            }
          }
        }
      }
    }
  }
}
""")
import scipy
from scipy.stats import spearmanr

def compare(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for key in a:
            compare(a[key],b[key])
    elif isinstance(a,float):
        assert abs(a-b)<1e-9,(a,b)
    else:
        assert a==b,(a,b)

for key in ["dataset_revision","source_bytes_sha256","features","splits"]:
    compare(result[key],reference[key])
assert set(data.index)-eligible=={31,134,231,242,271,305,350,351,352,353,354}
report={"archived_scores_match":True,"runtime":result["runtime"],"scipy":scipy.__version__,
        "release_sha256":digest(release_bytes),"duplicate_feature_rows":int(data.loc[sorted(eligible),features].duplicated().sum())}
test_sets=[]
for family,split in result["splits"].items():
    def members(part):
        return [int(x.removeprefix("run_")) for x in manifest[family+"_"+part]]
    fit=data.loc[members("train")+members("val")]
    test=data.loc[members("test")]
    test_sets.append(set(test.index))
    scores=split["targets"]["cd"]
    name=scores["selected_by_validation"]
    entry=scores["models"][name]
    predictor=model(name,entry["hyperparameter"]).fit(fit[features],fit.cd)
    pred=pd.Series(predictor.predict(test[features]),index=test.index)
    compare(metrics(test.cd,pred),entry["test"])
    def first(s,k):
        return sorted(map(int,s.index),key=lambda i:(s.at[i],i))[:k]
    best=first(test.cd,5)
    def decision(s):
        queue=first(s,10)
        missed=sorted(set(best)-set(queue))
        return dict(queue=queue,missed=missed,hits=5-len(missed),recall=(5-len(missed))/5,
                    regret=float(test.cd.loc[queue].min()-test.cd.min()),rho=float(spearmanr(s,test.cd).statistic))
    report[family]=dict(truth=best,selected=name,model=decision(pred),area=decision(test.frontal_area),
                        random_expected_hits=50/len(test),random_expected_recall=10/len(test),
                        rows_run_cd_prediction_area=[[int(i),float(test.cd.at[i]),float(pred.at[i]),float(test.frontal_area.at[i])] for i in test.index])
report["common_test_ids"]=sorted(map(int,test_sets[0]&test_sets[1]))
print("SCREEN_START")
print(json.dumps(report,allow_nan=False,indent=2))
print("SCREEN_END")
