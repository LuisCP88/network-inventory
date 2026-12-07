variable "aws_region" {
  description = "Region de AWS (eu-south-2 = Madrid, la mas cercana para Espana)"
  type        = string
  default     = "eu-south-2"
}

variable "home_ip_cidr" {
  description = "Tu IP publica en formato CIDR (ej: 85.50.10.20/32). Restringe SSH y acceso temporal a la API. Averigua la tuya en https://ifconfig.me"
  type        = string

  validation {
    condition     = can(cidrhost(var.home_ip_cidr, 0))
    error_message = "Debe ser un CIDR valido, por ejemplo 85.50.10.20/32"
  }
}
