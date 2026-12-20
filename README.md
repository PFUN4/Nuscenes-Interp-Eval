# nuscenes-interp-eval

Code and result summaries for the paper **"How Evaluator Interpolation Changes 3D Tracking Comparisons on nuScenes"**
(under review).

The official nuScenes tracking evaluator fills every gap in a submitted track with linearly interpolated boxes before
scoring. We score frozen tracker outputs twice, officially (**I1**) and with interpolation of predicted tracks
disabled (**I0**; ground truth is interpolated in both), and measure the difference per tracker, class and detector
with paired scene-bootstrap intervals and Holm correction.

The interpolation switch is proposed to the official devkit as an opt-in flag:
[nutonomy/nuscenes-devkit#1215](https://github.com/nutonomy/nuscenes-devkit/pull/1215)
(`TrackingEval(..., interpolate_predictions=False)`). Until it is merged, the experiment scripts here apply the same
change to the installed devkit at run time.

## What is here

| Folder | Contents |
|---|---|
| `experiments/<name>/` | one experiment per folder (`run.py` and helpers); folder names match `results/` |
| `results/<name>/` | the committed summaries (`summary*.json`) every number and figure of the paper is computed from |
| `experiments/holm_v1/` | Holm-adjusted families over the committed summaries |
| `experiments/claims_ledger_v1/` | re-derives every number written in the paper from `results/` (229 numbers) |
| `figures/make_figures.py` | builds the paper's figures and tables from `results/` |
| `docs/preregistration.md` | analyses, hypotheses and reading rules fixed before the final runs |

Not included: nuScenes data, detector outputs, tracker outputs and per-run devkit outputs (large, or not ours to
redistribute). Each experiment writes them when it runs.

## Check the paper's numbers without any data

The statistics and figures are computed from the committed summaries, so this needs only Python:

```bash
python experiments/holm_v1/run.py            # rewrites results/holm_v1/summary.json (identical)
python experiments/claims_ledger_v1/run.py   # re-derives the paper's numbers from results/
python figures/make_figures.py               # writes figures/figures/*.pdf and figures/tables/*.tex
```

## Re-run the experiments

### Environment

Python 3.8 with nuscenes-devkit 1.1.11, motmetrics 1.1.3, numpy 1.23.5, scipy 1.10.1, pandas 1.3.5,
scikit-learn and matplotlib 3.5.3. All analyses run on CPU. Third-party trackers run in their own environments, as
their authors specify.

### Work folder

Every script reads and writes under one work folder, written in the code as `/path/to/work`. Set it once:

```bash
bash configure.sh /absolute/path/to/work     # replaces /path/to/work in all scripts
```

The work folder holds the experiment folders (copy or link `experiments/*` into it) and these inputs:

| Path under the work folder | What | Source |
|---|---|---|
| `PCP-MV/data/nuscenes/` | nuScenes `v1.0-trainval` | nuscenes.org |
| `centerpoint_val/infos_val_10sweeps_withvelo_filter_True.json` | CenterPoint val detections | CenterPoint authors (github.com/tianweiy/CenterPoint) |
| `downloads/detection-mapillary/mapillary_val.json` | MonoDIS val detections | nuScenes detection baselines |
| `deca_streampetr_v1/out/results_nusc_val.json` | StreamPETR val detections | produced by `experiments/deca_streampetr_v1` (V2-99 checkpoint, commit 95f6470) |
| `PCP-MV/tools/nusc_tracking/res/` | PCP-MV tracker output | PCP-MV code release (not redistributed here) |
| `third_party/<tracker>/`, `envs/<name>/` | third-party trackers, at the commits below | the authors' repositories |
| `envs/pcp-mv/bin/python` | the Python 3.8 environment above | |

Third-party trackers, run unchanged with their authors' code and configuration: Poly-MOT (5fead68), MCTrack
(a648ee2), SimpleTrack (05c96bb), Fast-Poly (694dec3), 3DMOTFormer (9e88c24, retrained with its authors' config).
HOTA and IDF1 use our port of TrackEval (12c8791b), cross-checked against TrackEval itself in
`experiments/deca_trackeval_check_v1`.

### Which experiment gives which result

| Paper section | Experiments |
|---|---|
| Protocol; I1 vs I0 across trackers (LiDAR) | `deca_second_detector_v1`, `deca_fastpoly_v1`, `deca_published_trackers_v1`, `deca_3dmotformer_v1`, `deca_second_tracker_v1`, `deca_gapfill_v2`, `holm_v1` |
| Where the filled boxes land and what they score | `deca_filled_fate_v1`, `deca_filled_amota_v1`, `deca_filled_amota_v2`, `deca_box_counts_v1`, `deca_gap_count_v2` |
| The devkit's interpolation weights | `deca_interp_fix_v1`, `deca_interp_fix_cam_v1` |
| Score averaging | `deca_score_avg_v1` |
| Camera-only detections; localisation | `deca_streampetr_v1`, `deca_camera_monodis_v1`, `deca_camera_streampetr_v1`, `deca_loc_precision_v1` |
| Rankings and margins | `deca_rank_reversal_v1`, `deca_margin_change_v1` |
| A tracker's own predicted boxes | `deca_pred_horizon_v1`, `deca_pred_score_v1`, `deca_horizon_train_v1` |
| Reach/quality decomposition | `deca_ped_tracking_ceiling_v1`, `deca_ped_fragment_oracle_v1`, `deca_allclass_decomposition_v1`, `deca_allclass_decomposition_v2` |
| Fragment linking | `deca_gapfill_v1`, `deca_gapfill_v2`, `deca_linker_interaction_v1`, `deca_hota_idf1_v1`, `deca_hota_idf1_cross_v1` |
| Qualitative examples | `deca_qualitative_v1` |
| Devkit flag check | `devkit_check` (the flag reproduces our I0 and the official I1, max difference 1e-16) |

`deca_train32_b1r_contested_motion_8mkwq7t2/implementation_sources/` holds shared helpers (motion model, event
metrics) that several experiments import.

Each script's docstring states its inputs, its outputs, and, where it tests a hypothesis, the test and how the result
is read. Bootstrap seeds are fixed in the scripts. Run order follows the dependencies stated in each docstring; most
experiments need only the inputs above and the tracker outputs they produce.

## License

MIT (see `LICENSE`). Third-party trackers, TrackEval and the nuScenes devkit keep their own licenses and are not
included here; nuScenes data is subject to the nuScenes terms of use.

## Citation

To be added when the paper is published.
