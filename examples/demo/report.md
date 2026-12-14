# Translation review queue

**Paths needing review: 4 of 5**

Source: docs/en  
Target: docs/zh

| Document | Status | Translation edited since acknowledgement |
| --- | --- | --- |
| advanced\.md | Missing translation | N/A |
| contributing\.md | No review baseline | N/A |
| overview\.md | Source matches baseline | No |
| quickstart\.md | Source changed | Yes |
| retired\.md | Source missing | N/A |

## quickstart\.md

````diff
--- quickstart.md (reviewed)
+++ quickstart.md (current)
@@ -3,5 +3,7 @@
 Run the fictional Widget command:
 
 ```sh
-python widget.py --mode legacy
+python widget.py --mode current
 ```
+
+Use the new mode for current configuration files.
````

A matching source baseline does not verify translation quality or completeness. Review the source changes and the translation before acknowledging a document.
