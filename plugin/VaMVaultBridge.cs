// VAM Assistant — VaMVaultBridge Session Plugin by Saimairu
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using MVR.FileManagementSecure;
using SimpleJSON;
using UnityEngine;

namespace VaMVaultBridge
{
    public class VaMVaultBridge : MVRScript
    {
        private const string CmdPath = "Saves/PluginData/VaMVaultBridge/cmd.json";
        private const string StatusPath = "Saves/PluginData/VaMVaultBridge/status.json";
        private const string CuaResultPath = "Saves/PluginData/VaMVaultBridge/cua_extract_result.json";

        private JSONStorableString _statusText;
        private string _lastProcessedId = "";
        private float _nextPollTime = 0f;
        private bool _isBusy = false;

        public override void Init()
        {
            try
            {
                _statusText = new JSONStorableString("Status", "Ready (polling cmd.json)");
                CreateTextField(_statusText, false);

                UIDynamicButton rescanBtn = CreateButton("Rescan Packages Now", false);
                rescanBtn.button.onClick.AddListener(() =>
                {
                    if (!_isBusy)
                    {
                        StartCoroutine(ExecuteCommand("rescan", "", "", "", ""));
                    }
                });

                // Record existing cmd.json ID on startup so stale commands do not auto-fire
                if (FileManagerSecure.FileExists(CmdPath, true))
                {
                    string raw = FileManagerSecure.ReadAllText(CmdPath);
                    JSONNode node = JSON.Parse(raw);
                    if (node != null && node["id"] != null)
                    {
                        _lastProcessedId = node["id"].Value;
                    }
                }

                WriteStatus("ready", "Bridge initialized and listening.");
            }
            catch (Exception e)
            {
                SuperController.LogError("VaMVaultBridge Init error: " + e.Message);
            }
        }

        private void Update()
        {
            if (_isBusy || Time.realtimeSinceStartup < _nextPollTime)
            {
                return;
            }
            _nextPollTime = Time.realtimeSinceStartup + 0.5f;

            try
            {
                if (!FileManagerSecure.FileExists(CmdPath, true))
                {
                    return;
                }
                string raw = FileManagerSecure.ReadAllText(CmdPath);
                if (string.IsNullOrEmpty(raw))
                {
                    return;
                }
                JSONNode node = JSON.Parse(raw);
                if (node == null || node["id"] == null)
                {
                    return;
                }
                string id = node["id"].Value;
                if (string.IsNullOrEmpty(id) || id == _lastProcessedId)
                {
                    return;
                }
                _lastProcessedId = id;

                string action = node["action"] != null ? node["action"].Value : "";
                string uid = node["uid"] != null ? node["uid"].Value : "";
                string scene = node["scene"] != null ? node["scene"].Value : "";
                string personId = node["person_id"] != null ? node["person_id"].Value : "";
                string reqId = node["req_id"] != null ? node["req_id"].Value : "";

                if (!string.IsNullOrEmpty(action))
                {
                    StartCoroutine(ExecuteCommand(action, uid, scene, personId, reqId));
                }
            }
            catch (Exception e)
            {
                SuperController.LogError("VaMVaultBridge poll error: " + e.Message);
            }
        }

        private IEnumerator ExecuteCommand(string action, string uid, string scene, string personId, string reqId)
        {
            _isBusy = true;
            WriteStatus("rescanning", "Rescanning packages for " + (string.IsNullOrEmpty(uid) ? action : uid));
            if (_statusText != null) _statusText.val = "Rescanning packages...";

            SuperController.singleton.RescanPackages();
            yield return null;
            yield return null;

            if (action == "load_scene" && !string.IsNullOrEmpty(scene))
            {
                float deadline = Time.realtimeSinceStartup + 5.0f;
                while (!string.IsNullOrEmpty(uid) && !FileManagerSecure.PackageExists(uid) && Time.realtimeSinceStartup < deadline)
                {
                    yield return new WaitForSecondsRealtime(0.25f);
                }

                WriteStatus("loading", "Loading " + scene);
                if (_statusText != null) _statusText.val = "Loading " + scene;
                SuperController.singleton.Load(scene);
                WriteStatus("loaded", "Loaded " + scene);
                if (_statusText != null) _statusText.val = "Loaded: " + scene;
            }
            else if (action == "extract_cua" && !string.IsNullOrEmpty(scene))
            {
                yield return StartCoroutine(ExtractCuaCoroutine(uid, scene, personId, reqId));
            }
            else
            {
                WriteStatus("ready", "Rescan complete.");
                if (_statusText != null) _statusText.val = "Ready (rescan complete)";
            }

            _isBusy = false;
        }

        private IEnumerator ExtractCuaCoroutine(string uid, string scene, string personId, string reqId)
        {
            if (!string.IsNullOrEmpty(uid))
            {
                float pkgDeadline = Time.realtimeSinceStartup + 6.0f;
                while (!FileManagerSecure.PackageExists(uid) && Time.realtimeSinceStartup < pkgDeadline)
                {
                    yield return new WaitForSecondsRealtime(0.25f);
                }
            }

            try
            {
                WriteStatus("loading", "Loading scene for CUA extraction: " + scene);
                if (_statusText != null) _statusText.val = "Loading scene for CUA extraction...";
                SuperController.singleton.Load(scene);
            }
            catch (Exception e)
            {
                WriteCuaError(reqId, "Failed to initiate scene load: " + e.Message);
                WriteStatus("error", e.Message);
                if (_statusText != null) _statusText.val = "CUA extract error: " + e.Message;
                yield break;
            }

            // Wait several frames so SuperController.singleton.isLoading flips on
            for (int i = 0; i < 10; i++)
            {
                yield return null;
            }

            float loadDeadline = Time.realtimeSinceStartup + 40.0f;
            while (SuperController.singleton.isLoading && Time.realtimeSinceStartup < loadDeadline)
            {
                yield return new WaitForSecondsRealtime(0.25f);
            }

            // Allow ParentLink/PhysicsLink transforms and morphs to settle
            yield return new WaitForSecondsRealtime(1.0f);
            yield return new WaitForFixedUpdate();
            yield return new WaitForFixedUpdate();
            yield return new WaitForFixedUpdate();

            try
            {
                Atom rootAtom = !string.IsNullOrEmpty(personId) ? SuperController.singleton.GetAtomByUid(personId) : null;
                if (rootAtom == null || rootAtom.type != "Person")
                {
                    List<Atom> allAtoms = SuperController.singleton.GetAtoms();
                    for (int i = 0; i < allAtoms.Count; i++)
                    {
                        Atom a = allAtoms[i];
                        if (a != null && a.type == "Person")
                        {
                            rootAtom = a;
                            break;
                        }
                    }
                }

                if (rootAtom == null)
                {
                    WriteCuaError(reqId, "Person atom not found in loaded scene.");
                    WriteStatus("error", "Person atom not found.");
                    if (_statusText != null) _statusText.val = "CUA extract error: Person not found";
                    yield break;
                }

                JSONArray items = new JSONArray();
                List<Atom> atoms = SuperController.singleton.GetAtoms();
                for (int i = 0; i < atoms.Count; i++)
                {
                    Atom atom = atoms[i];
                    if (atom == null || atom.uid == rootAtom.uid || !atom.on || atom.type != "CustomUnityAsset" || atom.mainController == null)
                    {
                        continue;
                    }

                    JSONClass ctrlJson = atom.mainController.GetJSON(true, true, true);
                    if (ctrlJson == null || ctrlJson["linkTo"] == null)
                    {
                        continue;
                    }

                    string posState = ctrlJson["positionState"] != null ? ctrlJson["positionState"].Value : "";
                    string rotState = ctrlJson["rotationState"] != null ? ctrlJson["rotationState"].Value : "";
                    if (posState != "ParentLink" && rotState != "ParentLink")
                    {
                        continue;
                    }

                    string linkTo = ctrlJson["linkTo"].Value;
                    if (string.IsNullOrEmpty(linkTo))
                    {
                        continue;
                    }

                    int splitIndex = linkTo.LastIndexOf(':');
                    if (splitIndex <= 0)
                    {
                        continue;
                    }

                    string linkAtomUid = linkTo.Substring(0, splitIndex);
                    string linkRBName = linkTo.Substring(splitIndex + 1);
                    if (linkAtomUid != rootAtom.uid)
                    {
                        continue;
                    }

                    Rigidbody rbLink = null;
                    if (rootAtom.linkableRigidbodies != null)
                    {
                        for (int r = 0; r < rootAtom.linkableRigidbodies.Length; r++)
                        {
                            Rigidbody rb = rootAtom.linkableRigidbodies[r];
                            if (rb != null && rb.name == linkRBName)
                            {
                                rbLink = rb;
                                break;
                            }
                        }
                    }
                    if (rbLink == null)
                    {
                        continue;
                    }

                    Transform cuaT = atom.childAtomContainer != null ? atom.childAtomContainer.transform : atom.transform;
                    Vector3 linkPos = rbLink.transform.InverseTransformPoint(cuaT.position);
                    Vector3 linkRot = (Quaternion.Inverse(cuaT.rotation) * rbLink.transform.rotation).eulerAngles;

                    JSONArray storables = new JSONArray();
                    List<string> storableIds = atom.GetStorableIDs();
                    if (storableIds != null)
                    {
                        for (int s = 0; s < storableIds.Count; s++)
                        {
                            string sid = storableIds[s];
                            JSONStorable st = atom.GetStorableByID(sid);
                            if (st == null) continue;
                            JSONClass stJson = st.GetJSON(true, true, true);
                            if (stJson != null)
                            {
                                storables.Add(stJson);
                            }
                        }
                    }

                    JSONClass cuabLink = new JSONClass();
                    cuabLink["id"] = "cuabLinkTo";
                    cuabLink["linkTo"] = rbLink.name;
                    cuabLink["posx"] = linkPos.x.ToString("0.000000", CultureInfo.InvariantCulture);
                    cuabLink["posy"] = linkPos.y.ToString("0.000000", CultureInfo.InvariantCulture);
                    cuabLink["posz"] = linkPos.z.ToString("0.000000", CultureInfo.InvariantCulture);
                    cuabLink["rotx"] = linkRot.x.ToString("0.00000", CultureInfo.InvariantCulture);
                    cuabLink["roty"] = linkRot.y.ToString("0.00000", CultureInfo.InvariantCulture);
                    cuabLink["rotz"] = linkRot.z.ToString("0.00000", CultureInfo.InvariantCulture);
                    storables.Add(cuabLink);

                    JSONClass atomObj = new JSONClass();
                    atomObj["type"] = atom.type;
                    atomObj["setUnlistedParamsToDefault"] = "true";
                    atomObj["collisionEnabled"] = (atom.collisionEnabledJSON != null && atom.collisionEnabledJSON.val) ? "true" : "false";
                    atomObj["storables"] = storables;

                    JSONArray atomArr = new JSONArray();
                    atomArr.Add(atomObj);

                    JSONClass itemObj = new JSONClass();
                    itemObj["cua"] = atom.uid;
                    itemObj["atoms"] = atomArr;
                    items.Add(itemObj);
                }

                JSONClass result = new JSONClass();
                result["ok"] = "true";
                result["req_id"] = reqId;
                result["person_uid"] = rootAtom.uid;
                result["cua_count"] = items.Count.ToString(CultureInfo.InvariantCulture);
                result["items"] = items;
                FileManagerSecure.WriteAllText(CuaResultPath, result.ToString());

                WriteStatus("ready", "CUA extraction complete (" + items.Count + " items).");
                if (_statusText != null) _statusText.val = "Extracted " + items.Count + " CUA item(s)";
            }
            catch (Exception e)
            {
                WriteCuaError(reqId, e.Message);
                WriteStatus("error", e.Message);
                if (_statusText != null) _statusText.val = "CUA extract error: " + e.Message;
            }
        }

        private void WriteCuaError(string reqId, string message)
        {
            try
            {
                JSONClass err = new JSONClass();
                err["ok"] = "false";
                err["req_id"] = reqId;
                err["error"] = message;
                FileManagerSecure.WriteAllText(CuaResultPath, err.ToString());
            }
            catch (Exception e)
            {
                SuperController.LogError("VaMVaultBridge WriteCuaError error: " + e.Message);
            }
        }

        private void WriteStatus(string state, string message)
        {
            try
            {
                JSONClass obj = new JSONClass();
                obj["status"] = state;
                obj["message"] = message;
                obj["time"] = DateTime.UtcNow.ToString("o");
                FileManagerSecure.WriteAllText(StatusPath, obj.ToString());
            }
            catch (Exception e)
            {
                SuperController.LogError("VaMVaultBridge WriteStatus error: " + e.Message);
            }
        }
    }
}
