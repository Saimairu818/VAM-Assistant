// VAM Assistant — VaMVaultBridge Session Plugin by Saimairu
using System;
using System.Collections;
using MVR.FileManagementSecure;
using SimpleJSON;
using UnityEngine;

namespace VaMVaultBridge
{
    public class VaMVaultBridge : MVRScript
    {
        private const string CmdPath = "Saves/PluginData/VaMVaultBridge/cmd.json";
        private const string StatusPath = "Saves/PluginData/VaMVaultBridge/status.json";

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
                        StartCoroutine(ExecuteCommand("rescan", "", ""));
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

                if (!string.IsNullOrEmpty(action))
                {
                    StartCoroutine(ExecuteCommand(action, uid, scene));
                }
            }
            catch (Exception e)
            {
                SuperController.LogError("VaMVaultBridge poll error: " + e.Message);
            }
        }

        private IEnumerator ExecuteCommand(string action, string uid, string scene)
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
            else
            {
                WriteStatus("ready", "Rescan complete.");
                if (_statusText != null) _statusText.val = "Ready (rescan complete)";
            }

            _isBusy = false;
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
