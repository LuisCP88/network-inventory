variable "aws_region" {
  description = "Region de AWS. eu-north-1 (Estocolmo): activada por defecto en cuentas nuevas. eu-south-2 (Madrid) es opt-in y requiere activacion manual en la consola."
  type        = string
  default     = "eu-north-1"
}

variable "home_ip_cidr" {
  description = "Tu IP publica en formato CIDR (ej: 85.50.10.20/32). Restringe SSH y acceso temporal a la API. Averigua la tuya en https://ifconfig.me"
  type        = string

  validation {
    condition     = can(cidrhost(var.home_ip_cidr, 0))
    error_message = "Debe ser un CIDR valido, por ejemplo 85.50.10.20/32"
  }
}
