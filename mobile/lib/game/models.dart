import 'dart:ui';

const double kTileSize = 64.0;
const List<String> kWeaponOrder = ['pistol', 'smg', 'shotgun', 'rifle', 'rocket'];
const List<String> kDifficulties = ['Easy', 'Normal', 'Hard', 'Nightmare'];

class GameSettings {
  String difficulty = 'Normal';
  double screenShake = 1.0;
  bool damageNumbers = true;
  bool reducedMotion = false;
  double controlScale = 1.0;
  double controlOpacity = 0.88;
}

class WeaponSpec {
  final String id;
  final String name;
  final String pose;
  final double damage;
  final double fireRate;
  final bool auto;
  final int pellets;
  final double spreadDeg;
  final double reloadTime;
  final int magSize;
  final int reserveMax;
  final bool infiniteReserve;
  final double projSpeed;
  final double projRange;
  final double knockback;
  final double shake;
  final Color tracerColor;
  final bool explosive;
  final double blastRadius;

  WeaponSpec({
    required this.id,
    required this.name,
    required this.pose,
    required this.damage,
    required this.fireRate,
    required this.auto,
    required this.pellets,
    required this.spreadDeg,
    required this.reloadTime,
    required this.magSize,
    required this.reserveMax,
    required this.infiniteReserve,
    required this.projSpeed,
    required this.projRange,
    required this.knockback,
    required this.shake,
    required this.tracerColor,
    required this.explosive,
    required this.blastRadius,
  });

  factory WeaponSpec.fromJson(Map<String, dynamic> d) {
    final c = (d['tracer_color'] as List).map((e) => (e as num).toInt()).toList();
    return WeaponSpec(
      id: d['id'] as String,
      name: d['name'] as String,
      pose: d['pose'] as String,
      damage: (d['damage'] as num).toDouble(),
      fireRate: (d['fire_rate'] as num).toDouble(),
      auto: d['auto'] as bool,
      pellets: (d['pellets'] as num).toInt(),
      spreadDeg: (d['spread_deg'] as num).toDouble(),
      reloadTime: (d['reload_time'] as num).toDouble(),
      magSize: (d['mag_size'] as num).toInt(),
      reserveMax: (d['reserve_max'] as num).toInt(),
      infiniteReserve: d['infinite_reserve'] as bool,
      projSpeed: (d['proj_speed'] as num).toDouble(),
      projRange: (d['proj_range'] as num).toDouble(),
      knockback: (d['knockback'] as num).toDouble(),
      shake: (d['shake'] as num).toDouble(),
      tracerColor: Color.fromARGB(255, c[0], c[1], c[2]),
      explosive: d['explosive'] as bool,
      blastRadius: (d['blast_radius'] as num).toDouble(),
    );
  }
}

class WeaponSlot {
  final WeaponSpec spec;
  int mag;
  int reserve;

  WeaponSlot(this.spec)
      : mag = spec.magSize,
        reserve = spec.reserveMax;

  bool canReload() => mag < spec.magSize && (spec.infiniteReserve || reserve > 0);

  void finishReload() {
    final need = spec.magSize - mag;
    if (need <= 0) return;
    if (spec.infiniteReserve) {
      mag = spec.magSize;
    } else {
      final take = need < reserve ? need : reserve;
      mag += take;
      reserve -= take;
    }
  }

  void addAmmo(int amt) {
    if (!spec.infiniteReserve) {
      reserve = (reserve + amt).clamp(0, spec.reserveMax);
    }
  }
}

class EchoFrame {
  final double x;
  final double y;
  final double angleDeg;
  final bool firing;
  final String weaponId;
  EchoFrame(this.x, this.y, this.angleDeg, this.firing, this.weaponId);
}

class Actor {
  final String id;
  final String name;
  double x, y;
  double vx = 0, vy = 0;
  double angleDeg = 0;
  double radius;
  int team;
  bool isPlayer;
  String charSprite;
  bool isBoss;
  bool isEcho;
  bool corruptedEcho;
  String? eliteMod;

  double maxHp;
  double hp;
  bool alive = true;
  double speed;

  double dashTimer = 0;
  double dashCooldown = 0;
  double dashDirX = 1, dashDirY = 0;
  double invulnTimer = 0;

  List<WeaponSlot> weapons;
  int weaponIdx = 0;
  double fireCooldown = 0;
  double reloadTimer = 0;
  double meleeCooldown = 0;
  double meleeSwingTimer = 0;
  int grenades = 3;
  int maxGrenades = 5;
  double grenadeCooldown = 0;

  double damageMult = 1.0;
  double fireRateMult = 1.0;
  double speedMult = 1.0;
  double reloadMult = 1.0;
  double lifeSteal = 0.0;

  double overclockMeter = 0;
  bool overclockActive = false;
  double overclockHoldTime = 0;

  final List<EchoFrame> echoHistory = [];
  double echoSampleAccum = 0;
  List<EchoFrame> echoPlayback = [];
  int echoPlaybackIdx = 0;
  double echoTtl = 10.0;

  int bossPhase = 1;
  double bossAttackTimer = 0;

  double hitFlash = 0;
  double muzzleFlash = 0;
  int kills = 0;
  int deaths = 0;
  double respawnTimer = 0;
  double spawnX, spawnY;

  // Lightweight AI state
  String personality;
  double aiRepathTimer = 0;
  double aiGoalX = 0, aiGoalY = 0;
  bool aiHasLos = false;
  double aiReaction = 0;

  Actor({
    required this.id,
    required this.name,
    required this.x,
    required this.y,
    required this.weapons,
    this.team = 0,
    this.isPlayer = false,
    this.charSprite = 'soldier',
    this.maxHp = 100,
    this.speed = 285,
    this.radius = 18,
    this.isBoss = false,
    this.isEcho = false,
    this.corruptedEcho = false,
    this.eliteMod,
    this.personality = 'rusher',
  })  : hp = maxHp,
        spawnX = x,
        spawnY = y,
        aiGoalX = x,
        aiGoalY = y;

  WeaponSlot get currentSlot => weapons[weaponIdx];
  WeaponSpec get currentWeapon => weapons[weaponIdx].spec;
}

class Projectile {
  double x, y, prevX, prevY, vx, vy;
  double damage, knockback, remainingDist, radius, blastRadius;
  String ownerId;
  int team;
  Color color;
  bool explosive;
  bool alive = true;

  Projectile({
    required this.x,
    required this.y,
    required this.vx,
    required this.vy,
    required this.damage,
    required this.knockback,
    required this.ownerId,
    required this.team,
    required this.color,
    required this.remainingDist,
    this.explosive = false,
    this.blastRadius = 0,
  })  : prevX = x,
        prevY = y,
        radius = explosive ? 6.5 : 3.5;
}

class Grenade {
  double x, y, vx, vy;
  String ownerId;
  int team;
  double fuse = 1.3;
  bool alive = true;
  Grenade(this.x, this.y, this.vx, this.vy, this.ownerId, this.team);
}

class WorldProp {
  final String id;
  final String kind;
  final String tileKey;
  double x, y, w, h;
  double hp, maxHp;
  bool alive = true;
  bool solid;
  bool pushable;
  double mass;
  bool destructible;
  double vx = 0, vy = 0;
  double angle;
  bool isOpen = false;
  String lockedBy;
  String targetId;
  String orientation;
  double hitFlash = 0;
  double cooldown = 0;
  bool pressed = false;

  WorldProp({
    required this.id,
    required this.kind,
    required this.tileKey,
    required this.x,
    required this.y,
    required this.w,
    required this.h,
    required this.hp,
    required this.solid,
    required this.pushable,
    required this.mass,
    required this.destructible,
    this.angle = 0,
    this.lockedBy = '',
    this.targetId = '',
    this.orientation = 'h',
  }) : maxHp = hp;
}

class Pickup {
  final String kind;
  double x, y;
  double value;
  bool alive = true;
  double bob = 0;
  Pickup(this.kind, this.x, this.y, [this.value = 35]);
}

class Particle {
  double x, y, vx, vy, life, maxLife, size;
  Color color;
  Particle(this.x, this.y, this.vx, this.vy, this.life, this.size, this.color)
      : maxLife = life;
}

class Tracer {
  double x1, y1, x2, y2, life;
  Color color;
  double width;
  Tracer(this.x1, this.y1, this.x2, this.y2, this.color, this.width) : life = 0.06;
}

class Decal {
  final String kind;
  final double x, y, radius;
  final Color color;
  Decal(this.kind, this.x, this.y, this.radius, this.color);
}

class FloatingNum {
  double x, y, life;
  final String text;
  final Color color;
  FloatingNum(this.x, this.y, this.text, this.color) : life = 0.65;
}

class ArenaEvent {
  final String kind;
  double warningTimer;
  double activeTimer;
  final double x, y, radius;
  bool triggered = false;
  ArenaEvent(this.kind, this.warningTimer, this.activeTimer, this.x, this.y, this.radius);

  String get label => switch (kind) {
        'blackout' => 'POWER BLACKOUT',
        'lockdown' => 'SECTOR LOCKDOWN',
        'gas_leak' => 'TOXIC GAS LEAK',
        'supply_drop' => 'SUPPLY DROP INBOUND',
        _ => kind.toUpperCase(),
      };
}

class GasZone {
  final double x, y, radius;
  double ttl;
  GasZone(this.x, this.y, this.radius, this.ttl);
}

class StoryLevelMeta {
  final String id;
  final String name;
  final int act;
  final int index;
  final String objective;
  final String assetPath;
  const StoryLevelMeta(this.id, this.name, this.act, this.index, this.objective, this.assetPath);
}

const List<StoryLevelMeta> kStoryLevels = [
  StoryLevelMeta('story_00_tutorial', '00: BOOT CAMP', 0, 0, 'eliminate', 'assets/data/levels/story/00_tutorial.json'),
  StoryLevelMeta('story_01_breach', '1-1: SAFEHOUSE BREACH', 1, 1, 'eliminate', 'assets/data/levels/story/01_act1_breach.json'),
  StoryLevelMeta('story_02_convoy', '1-2: CONVOY ESCORT', 1, 2, 'escort', 'assets/data/levels/story/02_act1_convoy.json'),
  StoryLevelMeta('story_03_relay', '1-3: RELAY DEFENSE', 1, 3, 'hold', 'assets/data/levels/story/03_act1_relay.json'),
  StoryLevelMeta('story_04_boss_warden', '1-4: BOSS — WARDEN MK-IV', 1, 4, 'eliminate', 'assets/data/levels/story/04_act1_boss_warden.json'),
  StoryLevelMeta('story_05_ghost_gate', '2-1: GHOST GATE', 2, 5, 'infiltrate', 'assets/data/levels/story/05_act2_ghost_gate.json'),
  StoryLevelMeta('story_06_blackout', '2-2: REACTOR BLACKOUT', 2, 6, 'eliminate', 'assets/data/levels/story/06_act2_blackout.json'),
  StoryLevelMeta('story_07_extraction', '2-3: DATA COURIER', 2, 7, 'escort', 'assets/data/levels/story/07_act2_extraction.json'),
  StoryLevelMeta('story_08_boss_spectre', '2-4: BOSS — SPECTRE ZERO', 2, 8, 'eliminate', 'assets/data/levels/story/08_act2_boss_spectre.json'),
  StoryLevelMeta('story_09_lockdown', '3-1: FOUNDRY LOCKDOWN', 3, 9, 'hold', 'assets/data/levels/story/09_act3_lockdown.json'),
  StoryLevelMeta('story_10_sabotage', '3-2: VAULT SABOTAGE', 3, 10, 'infiltrate', 'assets/data/levels/story/10_act3_sabotage.json'),
  StoryLevelMeta('story_11_gauntlet', '3-3: THERMAL ESCAPE', 3, 11, 'escape', 'assets/data/levels/story/11_act3_gauntlet.json'),
  StoryLevelMeta('story_12_boss_inferno', '3-4: BOSS — OVERLORD INFERNO', 3, 12, 'eliminate', 'assets/data/levels/story/12_act3_boss_inferno.json'),
];
