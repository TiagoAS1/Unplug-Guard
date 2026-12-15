---
name: Hardware Support Report
about: Share your laptop model to improve Unplug Guard's native charge-limit diagnostics
title: "[Hardware] <Manufacturer> <Model> (<OS>)"
labels: hardware-support
assignees: ""
---

## Device Information

- **Manufacturer (e.g., Lenovo, ASUS, Dell, Samsung, Acer):**
- **Exact Model / SKU (e.g., Yoga Slim 7x 14Q8X9, ThinkPad X1 Carbon Gen 11):**
- **CPU Architecture:** (e.g., x86_64 / ARM64)
- **Operating System & Version:** (e.g., Windows 11 24H2, Ubuntu 24.04, Fedora 41)

## Native Charge-Limit Support

- **Does this laptop support a physical charge limit via firmware/BIOS or an official utility?** (Yes / No / Not sure)
- **Which official utility or kernel interface controls the limit?** (e.g., Lenovo Vantage, MyASUS, `charge_control_end_threshold`, `ideapad_acpi/conservation_mode`)
- **Exact path in the manufacturer's app (if applicable):**

## Diagnostic Output (Optional)

If possible, paste the output shown in Unplug Guard's **"Check Hardware Support"** screen (or the output of `python -c "from unplug_guard.core.hardware_check import run_hardware_check; print(run_hardware_check())"`):

```text
Paste here...
```

## Additional Notes

Add any relevant details about battery behavior or notifications on this model.
