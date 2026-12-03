# Production episodes

The goal is a recognizable situation, a visual change the audience can follow, and a return to the situation after the mechanism has been shown. Start with original subject-specific artwork and reuse the visible geometry through the explanation.

| Runnable example | Reusable approach |
| --- | --- |
| [Perspective](episodes/perspective.json) | A visible hand changes distance, a ruler verifies the unchanged physical length, and an angle arc follows both endpoints. Two repeated diagrams compare near and far. |
| [Clothespin](episodes/clothespin.json) | Fingers move two wooden jaws around the same hinge, the pieces separate in an exploded view, then the jaws close on cloth. |
| [Cold glass](episodes/cold-glass.json) | A ring appears on a tabletop as a glass lifts. A close section shows droplets on the outside, then a matched comparison checks the explanation. |

For a normal length episode, let the picture change with each idea in the narration. Aim for 75–110 seconds by default. The included episodes are shorter demonstration formats. Keep the first effect readable in 0–3 seconds, an intermediate cause-and-effect sequence, a contrast or return, and a readable recap.

## Review rubric

1. **Clarity without captions (30).** Watch the first time without using the text. Verify that the object, direction of change, mechanism and outcome can be inferred from the artwork. Check contact, direction, continuity and fixed dimensions.
2. **Visual grammar (25).** Compare paper tone, line weight, muted accent roles, framing, labels and recap in the rendered frames. Include whole-object views and close details where they support the explanation. Use the creator's chosen identity.
3. **Movement and rhythm (20).** Look for a meaningful early movement, changes within the frame, and enough time to read. Inspect a cut in motion. Check that position cues and effects land at the action.
4. **Composition and lettering (15).** Inspect at phone size. Verify that objects are large enough to read, labels have a clear target, the Arabic stays aligned, and layers remain within the frame.
5. **Finish (10).** Track cleanup of overlaps, unwanted flicker, edge clipping, audio timing and export results. Report the strongest example and any open defects. Check consistency across different topics.

Create contact sheets with `python scripts/review.py storyboard.json preview.mp4 --out review`. The printed art-change percentage excludes the main captions and flags unusually static samples. Review actual playback as well, since pixel differences also include scene changes and cannot establish the quality of the animation.

## Direction vocabulary

- **Whole and detail.** Use the same contour or visual anchor before and after a cutaway. A zoom, translucent shell, iris or traced label should disclose a specific internal part.
- **Physical causality.** Draw a hand, force, moving part or incoming signal. Show what that variable changes. Attach a signal path to the actual moving geometry.
- **Two states.** Keep a common scale and viewpoint when comparing a before/after or two conditions. Only the explanatory variable changes.
- **Final reference card.** Repeat the strongest picture, number up to three key stages, and leave a clear window to read it after the last reveal.
