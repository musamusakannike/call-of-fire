import 'dart:math' as math;
import 'package:flutter/material.dart';

/// Multi-touch virtual joystick rendered with Kenney Mobile Controls sprites.
class KenneyJoystick extends StatefulWidget {
  final double size;
  final double opacity;
  final String padAsset;
  final String nubAsset;
  final String? centerIconAsset;
  final Color activeTint;
  final void Function(double dx, double dy, bool active) onChanged;

  const KenneyJoystick({
    super.key,
    required this.size,
    required this.opacity,
    required this.padAsset,
    required this.nubAsset,
    required this.onChanged,
    this.centerIconAsset,
    this.activeTint = const Color(0xFFFF8A2A),
  });

  @override
  State<KenneyJoystick> createState() => _KenneyJoystickState();
}

class _KenneyJoystickState extends State<KenneyJoystick> {
  Offset _knob = Offset.zero;
  bool _active = false;

  void _update(Offset localPos) {
    final center = Offset(widget.size / 2, widget.size / 2);
    final maxR = widget.size * 0.36;
    var delta = localPos - center;
    final dist = delta.distance;
    if (dist > maxR) {
      delta = Offset(delta.dx / dist * maxR, delta.dy / dist * maxR);
    }
    setState(() {
      _knob = delta;
      _active = true;
    });
    widget.onChanged(delta.dx / maxR, delta.dy / maxR, true);
  }

  void _reset() {
    setState(() {
      _knob = Offset.zero;
      _active = false;
    });
    widget.onChanged(0, 0, false);
  }

  @override
  Widget build(BuildContext context) {
    final nubSize = widget.size * 0.44;
    return Opacity(
      opacity: _active ? math.min(1.0, widget.opacity + 0.12) : widget.opacity,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onPanStart: (d) => _update(d.localPosition),
        onPanUpdate: (d) => _update(d.localPosition),
        onPanEnd: (_) => _reset(),
        onPanCancel: _reset,
        child: SizedBox(
          width: widget.size,
          height: widget.size,
          child: Stack(
            alignment: Alignment.center,
            children: [
              Image.asset(
                widget.padAsset,
                width: widget.size,
                height: widget.size,
                color: _active ? widget.activeTint.withValues(alpha: 0.9) : null,
                colorBlendMode: _active ? BlendMode.modulate : null,
              ),
              Transform.translate(
                offset: _knob,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    Image.asset(
                      widget.nubAsset,
                      width: nubSize,
                      height: nubSize,
                    ),
                    if (widget.centerIconAsset != null)
                      Image.asset(
                        widget.centerIconAsset!,
                        width: nubSize * 0.56,
                        height: nubSize * 0.56,
                        color: _active ? widget.activeTint : Colors.white,
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Tactile Kenney mobile action button with icon, badge, and cooldown overlay.
class KenneyActionButton extends StatefulWidget {
  final double size;
  final double opacity;
  final String iconAsset;
  final String label;
  final String? badge;
  final bool ready;
  final bool highlighted;
  final Color accentColor;
  final bool hexagon;
  final VoidCallback onPressed;

  const KenneyActionButton({
    super.key,
    required this.size,
    required this.opacity,
    required this.iconAsset,
    required this.label,
    required this.onPressed,
    this.badge,
    this.ready = true,
    this.highlighted = false,
    this.accentColor = const Color(0xFFFF8A2A),
    this.hexagon = false,
  });

  @override
  State<KenneyActionButton> createState() => _KenneyActionButtonState();
}

class _KenneyActionButtonState extends State<KenneyActionButton> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    final baseAsset = widget.hexagon
        ? 'assets/controls/button_hexagon.png'
        : 'assets/controls/button_circle.png';
    final hiAsset = widget.hexagon
        ? 'assets/controls/button_hexagon_highlight.png'
        : 'assets/controls/button_circle_highlight.png';

    return Opacity(
      opacity: widget.ready ? widget.opacity : widget.opacity * 0.45,
      child: GestureDetector(
        onTapDown: (_) {
          setState(() => _down = true);
          if (widget.ready) widget.onPressed();
        },
        onTapUp: (_) => setState(() => _down = false),
        onTapCancel: () => setState(() => _down = false),
        child: SizedBox(
          width: widget.size,
          height: widget.size + 14,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              SizedBox(
                width: widget.size,
                height: widget.size,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    Image.asset(
                      (_down || widget.highlighted) ? hiAsset : baseAsset,
                      width: widget.size,
                      height: widget.size,
                      color: (widget.highlighted || _down)
                          ? widget.accentColor
                          : const Color(0xFF28364A),
                      colorBlendMode: BlendMode.modulate,
                    ),
                    Image.asset(
                      widget.iconAsset,
                      width: widget.size * 0.50,
                      height: widget.size * 0.50,
                      color: widget.highlighted ? const Color(0xFF38C8F5) : Colors.white,
                    ),
                    if (widget.badge != null)
                      Positioned(
                        right: 2,
                        top: 2,
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                          decoration: BoxDecoration(
                            color: const Color(0xFF101622),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(color: widget.accentColor, width: 1.2),
                          ),
                          child: Text(
                            widget.badge!,
                            style: const TextStyle(
                              fontFamily: 'KenneyNarrow',
                              fontSize: 10,
                              color: Colors.white,
                              fontWeight: FontWeight.bold,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              Text(
                widget.label,
                style: const TextStyle(
                  fontFamily: 'KenneyNarrow',
                  fontSize: 9,
                  color: Color(0xFFECF2F8),
                  shadows: [Shadow(color: Colors.black, blurRadius: 3)],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
